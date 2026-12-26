"""EK-033 phase 2: a name he corrected once is right in the next video of the same game or series.

The speech model hears a game's names its own way in every video ("Jatayoo" for Jatayu). When he corrects one (the page of `unclear`, or
`fixword --his`), what was heard, what is right and how it sounds are kept in the B-roll library's database (library.db, the table
heard_names: on this computer only), with the game or series the video is about (project.json "game" or "series"). In the next video of
that game the same mistakes are put right by themselves, right after `takes`, and told in one line.

Only names and terms, and only from his own answers. Another game: nothing is used. An ordinary word ("call", "kal") is never replaced by
itself, even when a name sounds like it: it only becomes the first guess on the list. Nothing with a "no" in it is changed. Undone with
`unclear <project> --undo`, forgotten with `unclear --forget "Jatayu"`; off: settings "remember_names": false.
"""
import re
from datetime import date
from pathlib import Path

from .common import load_json, norm_token, save_json, settings, sound_key, update_project

TABLE = """CREATE TABLE IF NOT EXISTS heard_names (
    wrong TEXT NOT NULL,                 -- as the speech model wrote it (small letters)
    right TEXT NOT NULL,                 -- as he wrote it
    sound TEXT NOT NULL,                 -- the wrong one's sound (common.sound_key, a word each)
    about TEXT NOT NULL,                 -- the game or series, as a key ('gta6')
    name TEXT NOT NULL,                  -- ... and as it is written
    genre TEXT,
    project TEXT,
    times INTEGER NOT NULL DEFAULT 1,    -- how many videos it was corrected or used in
    made TEXT,
    last TEXT,
    PRIMARY KEY (wrong, about)
)"""
SHORTEST = 3              # a sound shorter than this ("Ram" is "rm") fits too many words: only the same letters count then
MOST = 3                  # a name is at most this many words
ROMAN = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9'}


def key(name):
    """A game's or series' name so that its spellings are one: "Lanka VI" and "lanka 6"."""
    toks = re.findall(r'[^\W_]+', str(name or '').lower())
    return ''.join(toks[:1] + [ROMAN.get(t, t) for t in toks[1:]])


def sounds(text):
    return ' '.join(s for s in (sound_key(w) for w in str(text).split()) if s)


def _db(write=False):
    from . import library
    return library.connect(write=write)


def _there(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = 'heard_names'").fetchone() is not None


def rows(about=None):
    """[{'wrong', 'right', 'sound', 'about', 'name', ...}] kept so far, of one game or of all. No library, no names."""
    try:
        with _db() as con:
            if not _there(con):
                return []
            cur = con.execute('SELECT * FROM heard_names' + (' WHERE about = ?' if about else '') + ' ORDER BY name, right, wrong', (about,) if about else ())
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    except Exception:                                    # a library that can't be opened never stops an edit
        return []


def wanted(cfg=None):
    return bool((settings() if cfg is None else cfg).get('remember_names', True))


def about_of(pdir):
    """What the video is about: (key, name). project.json "game" or "series"; else a game a name is kept for already, when the title
    names it. ('', '') when nobody knows."""
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    name = str(p.get('game') or p.get('series') or '').strip()
    if name:
        return key(name), name
    titles = [key(t) for t in (p.get('title'), p.get('video_name'), (p.get('stream') or {}).get('title')) if t]
    got = [(r['about'], r['name']) for r in rows() if len(r['about']) >= 4 and any(r['about'] in t for t in titles)]
    return max(got, key=lambda x: len(x[0])) if got else ('', '')


def is_name(right):
    """A name or a term: short, and not only words everybody uses."""
    from .unclear import is_ordinary
    ws = str(right).split()
    return 0 < len(ws) <= MOST and not all(is_ordinary(w) for w in ws)


def learn(pdir, pairs):
    """His corrections [(what was heard, what is right)], the names among them kept. -> lines to print."""
    from .unclear import bare, negations
    if not wanted():
        return []
    pairs = [(bare(a), bare(b)) for a, b in pairs]
    pairs = [(a, b) for a, b in pairs if a and b and is_name(b) and len(a.split()) <= MOST and norm(a) != norm(b)
             and not negations(a) and not negations(b)]
    if not pairs:
        return []
    about, name = about_of(pdir)
    if not about:
        return [f"({', '.join(sorted({b for _, b in pairs}))}: not kept for the next video, I don't know which game or series this is: "
                f'python run.py unclear {Path(pdir).name} --game "<its name>")']
    today, genre = date.today().isoformat(), (load_json(Path(pdir) / 'project.json', {}) or {}).get('genre')
    try:
        with _db(write=True) as con:
            con.execute(TABLE)
            for a, b in pairs:
                con.execute('INSERT INTO heard_names (wrong, right, sound, about, name, genre, project, times, made, last) VALUES '
                            '(?, ?, ?, ?, ?, ?, ?, 1, ?, ?) ON CONFLICT(wrong, about) DO UPDATE SET right = excluded.right, '
                            'project = excluded.project, last = excluded.last, times = times + (project IS NOT excluded.project)',
                            (norm(a), b, sounds(a), about, name, genre, Path(pdir).name, today, today))
    except Exception as e:
        return [f'(the names could not be kept: {type(e).__name__}: {e})']
    return [f"kept for the next {name} video: {', '.join(sorted({b for _, b in pairs}))}"]


def norm(text):
    return ' '.join(t for t in (norm_token(w) for w in str(text).split()) if t)


def forget(name):
    """-> how many entries went ("Jatayu": what is right, or what was heard)."""
    n = norm(name)
    try:
        with _db(write=True) as con:
            if not _there(con):
                return 0
            gone = [(r[0], r[1]) for r in con.execute('SELECT wrong, about, right FROM heard_names').fetchall() if n in (r[0], norm(r[2]))]
            con.executemany('DELETE FROM heard_names WHERE wrong = ? AND about = ?', gone)
            return len(gone)
    except Exception:
        return 0


# ---------------------------------------------------------------- in the next video

def log_of(pdir):
    return Path(pdir) / 'unclear' / 'by-itself.json'


def find(words, kept, skip=()):
    """[(first word, how many, the name, what was heard)] where a kept name was heard wrong again. An ordinary word is left alone, and so
    is a word heard clearly that isn't written like a name (a capital letter, and never without one in this video)."""
    from .unclear import LOW_P, is_ordinary, negations, settled
    toks, snd = [norm_token(w['w']) for w in words], [sound_key(w['w']) for w in words]
    plain = {t for t, w in zip(toks, words) if w['w'][:1].islower()}

    def fits(k):
        return bool(words[k].get('unsure')) or words[k].get('p', 1.0) < LOW_P or (words[k]['w'][:1].isupper() and toks[k] not in plain)
    out, taken = [], set()
    for r in sorted(kept, key=lambda r: -len(r['wrong'].split())):
        if norm(r['right']) in skip:
            continue
        n = len(r['wrong'].split())
        for i in range(len(words) - n + 1):
            some = range(i, i + n)
            text = ' '.join(toks[i:i + n])
            same = text == r['wrong'] or (len(r['sound'].replace(' ', '')) >= SHORTEST and ' '.join(snd[i:i + n]) == r['sound'])
            if not same or text == norm(r['right']) or taken & set(some) or any(settled(words[k]) for k in some):
                continue
            if negations(text) or not any(fits(k) and not is_ordinary(words[k]['w']) for k in some):
                continue
            taken |= set(some)
            out.append((i, n, r['right'], ' '.join(words[k]['w'] for k in some)))
    return sorted(out)


def apply(pdir):
    """The names of this game put right as he said last time. Every video once; what he took back stays back. -> lines to print."""
    if not wanted():
        return []
    about, name = about_of(pdir)
    kept = rows(about) if about else []
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    log = load_json(log_of(pdir), {}) or {}
    got = find(words, kept, skip=set(log.get('back') or [])) if kept else []
    if not got:
        return []
    by_itself(pdir, words, got, f'as you told me last time ({name})')
    try:
        with _db(write=True) as con:
            for right in {g[2] for g in got}:
                con.execute('UPDATE heard_names SET times = times + 1, last = ?, project = ? WHERE about = ? AND right = ? AND project IS NOT ?',
                            (date.today().isoformat(), Path(pdir).name, about, right, Path(pdir).name))
    except Exception:
        pass
    return [f'Put right as you told me last time ({name}): {told(got)}. Wrong? Say it (python run.py unclear {Path(pdir).name} --undo).']


def told(got):
    """'Jatayoo -> Jatayu (4 places), ...'"""
    from .unclear import bare
    count = {}
    for _, _, right, was in got:
        count[(bare(was), right)] = count.get((bare(was), right), 0) + 1
    return ', '.join(f"{a} -> {b}" + (f' ({n} places)' if n > 1 else '') for (a, b), n in count.items())


def by_itself(pdir, words, got, why):
    """Corrections EditKaro makes without asking: written, and kept with the words as they were, so one command takes them back."""
    from . import fixword
    log = load_json(log_of(pdir), {}) or {}
    log.setdefault('done', []).extend({'at': words[i]['s'], 'end': words[i + n - 1]['e'], 'right': right, 'was': was, 'why': why,
                                       'old': words[i:i + n]} for i, n, right, was in got)
    done = fixword.put(pdir, [(i, n, right) for i, n, right, _ in got], words)
    save_json(log_of(pdir), log)
    return done


def undo(pdir):
    """What was put right by itself goes back, and is not done again in this video. -> lines to print."""
    from . import fixword
    from .unclear import locate
    log = load_json(log_of(pdir), {}) or {}
    done = log.get('done') or []
    if not done:
        return ['nothing was put right by itself in this video']
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    changes = []
    lines = load_json(Path(pdir) / 'transcript' / 'sentences.json') or []
    for d in done:
        hit = locate(words, {'a': d['at'], 'b': d['end'], 'text': d['right']})
        if not hit:
            continue                                     # (he corrected it himself since: his word stays)
        words = words[:hit[0]] + d['old'] + words[hit[0] + hit[1]:]
        changes.append({'old': d['right'], 'new': re.sub(r'[.,?!]+$', '', d['was']), 'gone': False,
                        'lines': {ln['n'] for ln in lines if ln['s'] - 0.02 <= d['at'] <= ln['e'] + 0.02}})
    fixword.write(pdir, words)
    fixword.reach(pdir, changes)
    save_json(log_of(pdir), {'back': sorted({*(log.get('back') or []), *(norm(d['right']) for d in done)}), 'done': []})
    return [f"back as heard: {', '.join(sorted({d['was'] for d in done}))}; not put right by itself again in this video"]


def is_about(pdir, name, what='game'):
    """project.json "game" or "series" set, and his corrections of this video kept for it."""
    update_project(pdir, {what: str(name).strip()})
    doc = load_json(Path(pdir) / 'unclear' / 'unclear.json', {}) or {}
    return learn(pdir, doc.get('his') or [])
