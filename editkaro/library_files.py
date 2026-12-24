"""The B-roll library's files (010, phase 2): the copies on this computer come and go, what was learned stays.

    python run.py library --check            which files are missing, unknown or damaged (reads each video's length)
    python run.py library --check --deep     the same, and every file's checksum is read again
    python run.py library --space            the space by kind, and the 20 biggest sources
    python run.py library --clean            what could be deleted to free space, with sizes (deletes nothing)
    python run.py library --clean --yes      delete exactly that list (only after the owner said yes; never a record)
    python run.py library --keep <source>    never delete this source's files (--unkeep: as before)

The files table: every video, piece, picture and GIF in the downloads folder, with its size, its length and a BLAKE2b
checksum. Deleting a file never deletes a record: the file only gets "present = 0", and the research behind it stays.

The five cases when a clip is needed (assets.piece() and assets.search_copy() follow them):
  A  the piece is there: it is used, no download.
  B  the piece is missing, but a whole file of that video is there (a link's video.mp4): the piece is cut from it.
  B' the piece is missing, only the 360p copy is there: only those seconds are fetched again, at full quality
     (the 360p copy can't give a full-quality clip).
  C  the piece is there, the 360p copy is not: the piece is used. The copy is fetched again only when a judge must look
     through the whole video again.
  D  nothing is on disk: fetched again from the saved link, then checked that it is the same video (the length within a
     second, the cuts where they were). If not, its moments are marked "times may be off" and a judge looks again.
  E  the site says it is gone (private, removed, blocked in India, no longer available): marked gone with the site's own
     words and the day, nothing is deleted, a piece still on disk still works, and a place that needs it is searched
     again for another source. Asked again after 30 days (some come back). A network error or a time-out, YouTube's
     "confirm you're not a bot" check and a wrong login never mark a video gone: only the site's own words do.

Space is always asked first, like `cleanup`. `library --clean` suggests (1) the 360p copies of sources unused for 60 days
(they come back in a minute when needed), (2) sheets and thumbnails, (3) the pieces of projects already cleaned up. It
never deletes a file a project in output/ still points at (Resolve would show it offline), a source used in 2 or more
videos or kept in a final edit, anything marked with `library --keep`, or any record.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from .common import fmt_size, settings

GONE_DAYS = 30            # a gone video is asked again after this
UNUSED_DAYS = 60          # `library --clean`: a 360p copy of a source unused this long may go
SAME_LENGTH = 1.0         # case D: the fetched video's length may differ this much (seconds) from the saved one
SAME_CUT = 0.6            # case D: a shot's cut may be this far (seconds) from the saved one
BIGGEST = 20
TEXT_REFS = ('.json', '.txt', '.md', '.lua', '.xml', '.fcpxml', '.edl', '.csv')
VIDEO_KINDS = ('search', 'piece', 'video', 'gif', 'stock')

# the site's own words for "this video is not there any more" (yt-dlp prints them after "ERROR:"). Not here, on purpose:
# "confirm you're not a bot" (YouTube's check on us, not on the video), "sign in to confirm your age" (it plays with a
# login), a wrong cookies file, "HTTP Error 429/5xx", "timed out", "Unable to download": a failed network is never gone.
GONE_WORDS = ('private video', 'video unavailable', 'this video is unavailable', 'this video has been removed',
              'video has been removed', 'has been terminated', 'removed by the uploader', 'account associated with this video',
              'no longer available', 'is not available in your country', 'blocked it in your country',
              'blocked it on copyright', 'who has blocked it', 'made this video available in your country', 'this video is not available',
              "sign in if you've been granted access", 'members-only content', 'this live event has ended',
              'violating youtube', 'does not exist')
NETWORK_WORDS = ('timed out', 'time out', 'timeout', 'connection', 'network', 'temporary failure', 'name resolution',
                 'getaddrinfo', 'unable to download', 'http error 429', 'http error 5', 'too many requests',
                 'ssl', 'try again later', 'confirm you', 'not a bot', 'sign in to confirm', 'rate-limited', 'captcha',
                 'cookies are no longer valid')     # (EK-017: YouTube refuses us, or took the login back)


def _today():
    return datetime.date.today().isoformat()


def _lib():
    from . import assets
    return assets.library()


def _output():
    from . import common
    return Path(common.OUTPUT)


# ---------------------------------------------------------------- what a file is

def kind_of(rel):
    """The kind of a file by its place and name (rel: inside the downloads folder, / slashes)."""
    p = Path(rel)
    n, ext = p.name.lower(), p.suffix.lower()
    if n == 'search.mp4':
        return 'search'
    if re.match(r'piece-[0-9.]+-[0-9.]+\.mp4$', n):
        return 'piece'
    if n in ('frames.json', 'frames.npy'):
        return 'frames'
    if n == 'map.json':
        return 'map'
    if 'sheet' in n or n.startswith('thumb') or p.parent.name in ('sheets', 'thumbs'):
        return 'sheet'
    if p.parts[:1] in (('giphy',), ('tumblr',), ('klipy',)) and ext in ('.mp4', '.gif', '.webm'):
        return 'gif'
    if p.parts[:1] == ('web',) and n in ('gif.mp4', 'original.gif'):      # 2.1.0: a GIF the page reader fetched
        return 'gif'
    if p.parts[:1] == ('stock',):
        return 'stock'
    if ext in ('.jpg', '.jpeg', '.png', '.webp'):
        return 'picture'
    if ext in ('.mp4', '.webm', '.mkv', '.mov', '.gif'):
        return 'video'
    return 'other'


def piece_span(rel):
    """(start, end) of a piece's name, else (None, None)."""
    m = re.match(r'piece-([0-9.]+)-([0-9.]+)\.mp4$', Path(rel).name)
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def _owners(recs):
    """{folder or file (rel): source id} from the records: a file belongs to the source whose folder it is in, or whose
    file it is (a GIF's fingerprint folder giphy/<id>/ belongs to giphy/<id>.mp4's source)."""
    out = {}
    for aid, rec in recs.items():
        if rec.get('folder'):
            out[rec['folder'].strip('/')] = aid
        f = rec.get('file')
        if f:
            out[Path(f).as_posix()] = aid
            if Path(f).suffix.lower() in ('.mp4', '.webm', '.mkv', '.mov', '.gif'):
                out[Path(f).with_suffix('').as_posix()] = aid
    return out


def _owner_of(rel, owners):
    if rel in owners:
        return owners[rel]
    p = Path(rel)
    for parent in p.parents:
        k = parent.as_posix()
        if k in owners:
            return owners[k]
    return None


def inventory(lib=None, recs=None):
    """[{rel, size, kind, source, mtime}] of every file in the downloads folder. (The library's own database and its
    copies are not inside it.)"""
    from . import library as libdb
    lib = Path(lib or _lib())
    if recs is None:
        with libdb.connect() as con:
            recs = {a: json.loads(d) for a, d in con.execute('SELECT id, data FROM sources')}
    owners = _owners(recs)
    out = []
    for root, _, files in os.walk(lib):
        for f in files:
            p = Path(root) / f
            try:
                st = p.stat()
            except OSError:
                continue
            rel = p.relative_to(lib).as_posix()
            if rel in ('index.json', 'index-before-library.json') or rel.startswith(('library-backups/', 'keys', 'library.db')):
                continue
            out.append({'rel': rel, 'size': st.st_size, 'kind': kind_of(rel), 'source': _owner_of(rel, owners),
                        'mtime': st.st_mtime})
    return out


def checksum(path):
    h = hashlib.blake2b(digest_size=20)
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def length_of(path):
    """A video file's length in seconds by ffprobe, None when it can't be read (damaged, or no ffprobe)."""
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        v = (r.stdout or '').strip().splitlines()
        return float(v[0]) if r.returncode == 0 and v and v[0] not in ('', 'N/A') else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- the files table

def register(path, source=None, kind=None, probe=True):
    """A file just made or fetched is written in the files table (size, length, checksum). Never stops a step: a
    database problem is left to `library --check`."""
    from . import library as libdb
    lib = _lib()
    try:
        rel = Path(path).resolve().relative_to(Path(lib).resolve()).as_posix()
    except (ValueError, OSError):
        return
    kind = kind or kind_of(rel)
    a, b = piece_span(rel)
    try:
        size = Path(path).stat().st_size
        dur = length_of(path) if probe and kind in VIDEO_KINDS else None
        digest = checksum(path)
        with libdb.connect(write=True) as con:
            con.execute(
                'INSERT INTO files (source, kind, path, start_s, end_s, duration, bytes, checksum, present, verified, made) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?) ON CONFLICT(path) DO UPDATE SET source = excluded.source, '
                'kind = excluded.kind, start_s = excluded.start_s, end_s = excluded.end_s, duration = excluded.duration, '
                'bytes = excluded.bytes, checksum = excluded.checksum, present = 1, verified = excluded.verified',
                (source if source and con.execute('SELECT 1 FROM sources WHERE id = ?', (source,)).fetchone() else None,
                 kind, rel, a, b, dur, size, digest, _today() if dur or not probe or kind not in VIDEO_KINDS else None,
                 _today()))
    except libdb.NotInTests:
        raise
    except Exception:
        return


def quick_ok(path):
    """The quick check before every use: the file is there, not empty, and its size is the one written down (a file
    never written down passes). A damaged one is left for `library --check`."""
    from . import library as libdb
    p = Path(path)
    try:
        size = p.stat().st_size
    except OSError:
        return False
    if size == 0:
        return False
    try:
        rel = p.resolve().relative_to(Path(_lib()).resolve()).as_posix()
        with libdb.connect() as con:
            r = con.execute('SELECT bytes FROM files WHERE path = ? AND present = 1', (rel,)).fetchone()
    except libdb.NotInTests:
        raise
    except Exception:
        return True
    return r is None or r[0] is None or r[0] == size


def scan(deep=False, probe=True):
    """Look at every file: new ones are written down (with their checksum and length), vanished ones are marked
    present = 0 (never forgotten), a changed size or a wrong checksum is reported. -> a dict of what was found."""
    from . import library as libdb
    lib = Path(_lib())
    res = {'files': 0, 'new': 0, 'missing': [], 'changed': [], 'damaged': [], 'unplayable': [], 'unknown': [],
           'short': [], 'no_ffprobe': False}
    with libdb.connect(write=True) as con:
        recs = {a: json.loads(d) for a, d in con.execute('SELECT id, data FROM sources')}
        inv = {f['rel']: f for f in inventory(lib, recs)}
        known = {r[0]: r for r in con.execute('SELECT path, id, source, kind, bytes, checksum, present, verified, duration '
                                              'FROM files')}
        for rel, f in inv.items():
            res['files'] += 1
            row = known.get(rel)
            full = lib / rel
            a, b = piece_span(rel)
            dur = None
            if row is None:
                res['new'] += 1
                dur = length_of(full) if probe and f['kind'] in VIDEO_KINDS else None
                con.execute('INSERT INTO files (source, kind, path, start_s, end_s, duration, bytes, checksum, present, '
                            'verified, made) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)',
                            (f['source'], f['kind'], rel, a, b, dur, f['size'], checksum(full),
                             _today() if dur is not None or not (probe and f['kind'] in VIDEO_KINDS) else None, _today()))
                row = (rel, None, f['source'], f['kind'], f['size'], None, 1, None, dur)
                if probe and f['kind'] in VIDEO_KINDS and dur is None:
                    res['unplayable'].append(rel)
            else:
                _, fid, src, kind, size, digest, present, verified, olddur = row
                if size is not None and size != f['size']:
                    res['changed'].append(rel)
                    digest, verified = checksum(full), None
                    con.execute('UPDATE files SET bytes = ?, checksum = ?, verified = NULL WHERE path = ?',
                                (f['size'], digest, rel))
                elif deep and digest and checksum(full) != digest:
                    res['damaged'].append(rel)
                    verified = None
                    con.execute('UPDATE files SET verified = NULL WHERE path = ?', (rel,))
                if probe and f['kind'] in VIDEO_KINDS and (verified is None or deep):
                    dur = length_of(full)
                    if dur is None:
                        res['unplayable'].append(rel)
                    else:
                        con.execute('UPDATE files SET duration = ?, verified = ? WHERE path = ?', (dur, _today(), rel))
                else:
                    dur = olddur
                con.execute('UPDATE files SET present = 1, source = ?, kind = ? WHERE path = ?',
                            (f['source'], f['kind'], rel))
                row = (rel, fid, f['source'], f['kind'], f['size'], digest, 1, verified, dur)
            if f['kind'] == 'search' and f['source'] and dur:
                saved = (recs.get(f['source']) or {}).get('duration')
                if isinstance(saved, (int, float)) and saved - dur > 2.0:
                    res['short'].append(rel)
            if not f['source']:
                res['unknown'].append(rel)
        for rel, row in known.items():                      # gone from the disk: marked, never forgotten
            if rel not in inv:
                if row[6]:
                    con.execute('UPDATE files SET present = 0 WHERE path = ?', (rel,))
                res['missing'].append(rel)
        for aid, rec in recs.items():                       # a record's own file that was never written down
            f = rec.get('file')
            if f and Path(f).as_posix() not in known and Path(f).as_posix() not in inv:
                rel = Path(f).as_posix()
                con.execute('INSERT OR IGNORE INTO files (source, kind, path, present, made) VALUES (?, ?, ?, 0, ?)',
                            (aid, kind_of(rel), rel, _today()))
                res['missing'].append(rel)
    return res


def mark_missing():
    """After a clean-up deleted files: what is gone from the disk gets present = 0 (a quick look, no checksums)."""
    from . import library as libdb
    lib = Path(_lib())
    try:
        with libdb.connect(write=True) as con:
            for fid, rel in con.execute('SELECT id, path FROM files WHERE present = 1').fetchall():
                if not (lib / rel).exists():
                    con.execute('UPDATE files SET present = 0 WHERE id = ?', (fid,))
    except libdb.NotInTests:
        raise
    except Exception:
        return


# ---------------------------------------------------------------- the five cases

def classify(stderr):
    """('gone', the site's words) | ('network', None) | ('other', None) for a failed yt-dlp run. Only the site's own words
    make 'gone'; a network error, a time-out, the sign-in check on us or anything unclear never does."""
    low = (stderr or '').lower()
    gone = next((w for w in GONE_WORDS if w in low), None)
    if gone and not any(w in low for w in NETWORK_WORDS):
        line = next((ln.strip() for ln in (stderr or '').splitlines() if gone in ln.lower()), gone)
        return 'gone', re.sub(r'^ERROR:\s*(\[[^\]]+\]\s*)?', '', line)[:200]
    if any(w in low for w in NETWORK_WORDS):
        return 'network', None
    return 'other', None


def status(aid):
    """('ok'|'gone'|'replaced', gone_why, gone_checked, replaced_by) of a source, ('ok', None, None, None) when unknown."""
    from . import library as libdb
    with libdb.connect() as con:
        r = con.execute('SELECT status, gone_why, gone_checked, replaced_by FROM sources WHERE id = ?', (aid,)).fetchone()
    return tuple(r) if r else ('ok', None, None, None)


def mark_gone(aid, why):
    """The site said it: status gone, its words and the day. Nothing is deleted. (A source not in the library is left.)"""
    from . import library as libdb
    with libdb.connect(write=True) as con:
        con.execute("UPDATE sources SET status = 'gone', gone_why = ?, gone_checked = ? WHERE id = ?", (why, _today(), aid))


def mark_ok(aid):
    """A gone video that answers again (some come back)."""
    from . import library as libdb
    with libdb.connect(write=True) as con:
        con.execute("UPDATE sources SET status = 'ok', gone_why = NULL, gone_checked = ? WHERE id = ? AND status = 'gone'",
                    (_today(), aid))


def set_replaced(aid, other):
    """Another source stands in for a gone one: `replaced_by` says which (the record and its moments stay)."""
    from . import library as libdb
    with libdb.connect(write=True) as con:
        con.execute("UPDATE sources SET status = 'replaced', replaced_by = ? WHERE id = ? AND status = 'gone'", (other, aid))


def skip_gone(aid, today=None):
    """True when the site said (less than 30 days ago) that this source is gone: don't ask it again yet. After 30 days it
    is asked again (some come back). A source the library doesn't know is never skipped."""
    try:
        st, why, checked, rep = status(aid)
    except Exception as e:
        if e.__class__.__name__ == 'NotInTests':
            raise
        return False
    if st not in ('gone', 'replaced'):
        return False
    try:
        age = ((today or datetime.date.today()) - datetime.date.fromisoformat((checked or '')[:10])).days
    except ValueError:
        return False
    return age < GONE_DAYS


def failed(aid, stderr):
    """A download failed: if the site's own words say it is gone, mark it (never on a network error). -> 'gone' | 'other'."""
    kind, why = classify(stderr)
    if kind == 'gone':
        try:
            mark_gone(aid, why)
            print(f'   ! {aid} is gone from the internet ({why}). Its record and moments stay; a place that needs it is '
                  f'searched again for another source', flush=True)
        except Exception as e:
            if e.__class__.__name__ == 'NotInTests':
                raise
        return 'gone'
    return 'other'


def whole_file(folder):
    """A whole video of a source on disk (a link's video.mp4, or a full-quality file), or None: case B."""
    for name in ('video.mp4', 'full.mp4'):
        p = Path(folder) / name
        if p.exists() and quick_ok(p):
            return p
    return None


def cut_piece(src, out, lo, hi):
    """Case B: a piece cut from a whole file with ffmpeg (no download). -> out, or None."""
    from . import card
    from .fit import size_of
    size = size_of(src)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{lo:.2f}', '-i', str(src), '-t', f'{hi - lo:.2f}',
                        *card.x264_or_card('pieces', size[1] if size else 0), '-c:a', 'aac', str(out)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return Path(out) if r.returncode == 0 and Path(out).exists() and Path(out).stat().st_size else None


def web_length(vid, run, url=None):
    """The saved link's video length from the site (case D's first question; one quick call). -> (seconds or None, stderr).
    url: a video of another site (Dailymotion, the Internet Archive); YouTube's by default."""
    r = run('--skip-download', '--print', '%(duration)s', url or f'https://www.youtube.com/watch?v={vid}', timeout=120)
    v = ((r.stdout or '').strip().splitlines() or [''])[-1]
    try:
        return (float(v) if r.returncode == 0 else None), (r.stderr or '')
    except ValueError:
        return None, (r.stderr or '')


def same_video(aid, path, lo, hi, now_length=None, detect=None):
    """Case D's check that a video fetched again is the one saved. -> (True|False, why). The length within a second, and
    the cuts inside the piece where they were (the shots kept with the record). Not sure (no cuts on either side, no saved
    shots, no length) counts as the same: only a clear difference says no."""
    from . import library as libdb
    with libdb.connect() as con:
        r = con.execute('SELECT duration, shots FROM sources WHERE id = ?', (aid,)).fetchone()
    saved_len = r[0] if r else None
    saved = json.loads(r[1]) if r and r[1] else []
    if saved_len and now_length and abs(saved_len - now_length) > SAME_LENGTH:
        return False, f'its length is now {now_length:.1f} s, it was {saved_len:.1f} s'
    if not saved:
        return True, 'the length matches (no shots were saved to compare)'
    want = [round(s[0], 2) for s in saved if lo + 0.5 < s[0] < hi - 0.5]
    try:
        if detect is None:
            from . import shots as shotlib
            detect = lambda p: shotlib.detect(p, min_shot=0.4)[0]
        got = [round(lo + s[0], 2) for s in detect(str(path))[1:]]
    except Exception:
        return True, 'the length matches (the cuts could not be read)'
    got = [t for t in got if lo + 0.5 < t < hi - 0.5]
    if not want and not got:
        return True, 'the length matches (no cuts in the piece)'
    hit = sum(1 for t in want if any(abs(t - g) <= SAME_CUT for g in got))
    back = sum(1 for g in got if any(abs(t - g) <= SAME_CUT for t in want))
    if (want and hit < len(want) / 2) or (got and back < len(got) / 2):
        return False, f'the cuts moved ({hit} of {len(want)} saved cuts found)'
    return True, 'the length and the cuts match'


def times_may_be_off(aid, why):
    """A re-uploaded or re-edited video: its moments' times may be off. Marked in its record; a judge looks again."""
    from . import library as libdb
    with libdb.connect(write=True) as con:
        r = con.execute('SELECT data FROM sources WHERE id = ?', (aid,)).fetchone()
        if r:
            rec = json.loads(r[0])
            rec['times_may_be_off'] = why
            con.execute('UPDATE sources SET data = ? WHERE id = ?', (libdb._dump(rec), aid))
    print(f'   ! {aid}: it is not the same video any more ({why}); its moments are marked "times may be off" and a judge '
          f'looks at it again', flush=True)


def nothing_on_disk(folder):
    folder = Path(folder)
    return not folder.exists() or not any(p.suffix.lower() in ('.mp4', '.webm', '.mkv') for p in folder.glob('*'))


# ---------------------------------------------------------------- `library --check`

def check(deep=False):
    """Print what is missing, unknown or damaged; every missing file keeps its record. -> the scan's dict."""
    from . import library as libdb
    res = scan(deep=deep)
    lib = Path(_lib())
    with libdb.connect() as con:
        rows = con.execute('SELECT s.id, s.status, s.gone_why, s.folder, s.title FROM sources s').fetchall()
        files = con.execute('SELECT source, kind, present FROM files WHERE source IS NOT NULL').fetchall()
    by = {}
    for src, kind, present in files:
        by.setdefault(src, {}).setdefault(kind, []).append(present)
    cases = {'B': [], 'C': [], 'D': [], 'E': []}
    for aid, st, why, folder, title in rows:
        if st == 'gone':
            cases['E'].append((aid, why))
            continue
        if not aid.startswith(('yt:', 'dm:', 'ia:')):
            continue
        k = by.get(aid, {})
        piece_missing = any(not p for p in k.get('piece', []))
        piece_there = any(k.get('piece', []))
        copy_there = any(k.get('search', []))
        copy_missing = bool(k.get('search')) and not copy_there
        if folder and not piece_there and not copy_there and not (lib / folder).exists():
            cases['D'].append((aid, title))
        elif piece_missing and not piece_there and copy_there:
            cases['B'].append((aid, title))
        elif copy_missing and piece_there:
            cases['C'].append((aid, title))
    print(f"-> checked {res['files']} files in {lib}" + (' (checksums read again)' if deep else '')
          + f": {res['new']} new, {len(res['missing'])} missing, {len(res['changed'])} changed, "
          f"{len(res['damaged'])} damaged, {len(res['unplayable'])} that do not play, {len(res['unknown'])} nobody knows")
    for key, what in (('changed', 'changed in size since they were written down'),
                      ('damaged', 'damaged (the checksum is not the one written down)'),
                      ('unplayable', 'could not be read as a video (damaged, or ffprobe missing)'),
                      ('short', '360p copies much shorter than their video (cut short?)'),
                      ('unknown', 'files in the library folder that no record points at (kept; nothing deletes them)')):
        if res[key]:
            print(f'   {len(res[key])} {what}: ' + ', '.join(res[key][:5]) + (' ...' if len(res[key]) > 5 else ''))
    if res['missing']:
        print(f"   {len(res['missing'])} file(s) missing: their records, moments and uses stay in the library; the next "
              f"edit that needs one fetches it again")
    for letter, what in (('B', "the piece is missing, the 360p copy is there: only those seconds are fetched again (B')"),
                         ('C', 'the 360p copy is missing, the piece is there: the piece is used; the copy only if a judge '
                               'must look again (C)'),
                         ('D', 'nothing on disk: fetched again from the saved link, then checked it is the same video (D)'),
                         ('E', 'gone from the internet: their records stay; a place that needs one is searched again (E)')):
        if cases[letter]:
            print(f'   {len(cases[letter])} source(s) where {what}: '
                  + ', '.join(f'{a}' + (f' ({w})' if letter == 'E' and w else '') for a, w in cases[letter][:4])
                  + (' ...' if len(cases[letter]) > 4 else ''))
    if not any(res[k] for k in ('missing', 'changed', 'damaged', 'unplayable', 'unknown')) and not any(cases.values()):
        print('   everything is where it should be')
    return res


# ---------------------------------------------------------------- `library --space` and `library --clean`

KIND_NAMES = {'search': '360p copies (to look through)', 'piece': 'pieces (full quality, used)', 'picture': 'pictures',
              'gif': 'GIFs', 'frames': 'fingerprints and shots', 'map': 'maps', 'sheet': 'sheets and thumbnails',
              'video': 'videos from links', 'stock': 'stock clips', 'other': 'other'}


def space():
    """Print the space by kind and the 20 biggest sources (a quick look: no checksums)."""
    from . import library as libdb
    lib = Path(_lib())
    with libdb.connect() as con:
        recs = {a: json.loads(d) for a, d in con.execute('SELECT id, data FROM sources')}
        kept = {a for (a,) in con.execute('SELECT id FROM sources WHERE kept = 1')}
    inv = inventory(lib, recs)
    kinds, per = Counter(), Counter()
    for f in inv:
        kinds[f['kind']] += f['size']
        per[f['source'] or '(nobody knows)'] += f['size']
    print(f'-> the space in {lib}: {fmt_size(sum(kinds.values()))} in {len(inv)} files')
    for k, v in kinds.most_common():
        print(f'   {KIND_NAMES.get(k, k)}: {fmt_size(v)}')
    print(f'   the {min(BIGGEST, len(per))} biggest sources:')
    for aid, n in per.most_common(BIGGEST):
        title = (recs.get(aid) or {}).get('title') or ''
        print(f"     {fmt_size(n):>9}  {aid}{'  [kept]' if aid in kept else ''}  {title[:60]}")
    limit = float(settings().get('asset_cache_gb', 30))
    total = sum(kinds.values()) / 1e9
    if total > limit:
        print(f'   ! over the limit ({limit:g} GB, settings asset_cache_gb): `python run.py library --clean` shows what '
              f'could go')
    return kinds


def project_refs(lib=None):
    """{rel} of the library files the projects in output/ still point at (their timeline, B-roll and Resolve files name
    them by path): those are never deleted, Resolve would show them offline."""
    lib = Path(lib or _lib())
    # 2.1.1: the library under every name it has: as given, and where it really is (a folder moved to another drive
    # with a link left behind, a short Windows name): projects name it the way it was given when they were made
    prefixes = {str(p).replace('\\', '/').rstrip('/').lower() + '/' for p in (lib, lib.absolute(), lib.resolve())}
    pat = re.compile('(?:' + '|'.join(re.escape(x) for x in sorted(prefixes, key=len, reverse=True)) + r')([^"\'\s,<>|*?]+)')
    refs = set()
    out = _output()
    if not out.is_dir():
        return refs
    for proj in out.iterdir():
        if not proj.is_dir():
            continue
        base = len(proj.parts)
        for root, dirs, files in os.walk(proj):
            depth = len(Path(root).parts) - base
            dirs[:] = [d for d in dirs if depth < 3 and d not in ('media', 'frames', 'sheets', 'clips', 'cache')]
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() not in TEXT_REFS:
                    continue
                try:
                    if p.stat().st_size > 30_000_000:
                        continue
                    text = p.read_text(encoding='utf-8', errors='replace')
                except OSError:
                    continue
                text = text.replace('\\\\', '/').replace('\\', '/').lower()
                for m in pat.findall(text):
                    refs.add(m.rstrip('./'))
    return refs


def _cleaned(project):
    """True when a project is cleaned up (its project.json says so) or its folder is gone."""
    from .common import load_json
    d = _output() / (project or '')
    if not project or not d.is_dir():
        return True
    return bool((load_json(d / 'project.json', {}) or {}).get('cleaned'))


def clean_plan(now=None):
    """[(step, rel, bytes, source)] what `library --clean` would delete, in this order, and [(why, rel)] what it keeps:
    (1) 360p copies of sources unused for 60 days, (2) sheets and thumbnails, (3) pieces of projects already cleaned
    up. Never: a file a project still points at, a source used in 2 or more videos or kept in a final edit, anything kept
    by `library --keep`, any record."""
    from . import library as libdb
    lib = Path(_lib())
    today = (now or datetime.datetime.now())
    cutoff = today - datetime.timedelta(days=UNUSED_DAYS)
    with libdb.connect() as con:
        recs = {a: json.loads(d) for a, d in con.execute('SELECT id, data FROM sources')}
        kept = {a for (a,) in con.execute('SELECT id FROM sources WHERE kept = 1')}
        uses = {}
        for src, proj, date, data in con.execute('SELECT source, project, date, data FROM uses'):
            uses.setdefault(src, []).append((proj, date or '', data))
    refs = project_refs(lib)
    plan, keeps = [], []
    for f in inventory(lib, recs):
        aid, rel, kind = f['source'], f['rel'], f['kind']
        if kind not in ('search', 'sheet', 'piece'):
            continue
        u = uses.get(aid, [])
        why = None
        if aid in kept:
            why = 'kept by you (library --keep)'
        elif rel.lower() in refs:
            why = 'a project still points at it'
        elif len({p for p, _, _ in u}) >= 2:
            why = 'used in 2 or more videos (a favourite)'
        elif any('in_final' in d for _, _, d in u):
            why = 'kept in a final edit'
        if kind == 'search':
            last = max([d for _, d, _ in u] + [(recs.get(aid) or {}).get('fetched') or ''], default='')
            try:
                recent = datetime.datetime.fromisoformat(last[:10]) > cutoff if last else False
            except ValueError:
                recent = False
            if datetime.datetime.fromtimestamp(f['mtime']) > cutoff:
                recent = True
            if recent and not why:
                why = 'used or fetched in the last 60 days'
            step = '360p copies of sources unused for 60 days (they come back in a minute when needed)'
        elif kind == 'sheet':
            step = 'sheets and thumbnails'
        else:
            if not u or not all(_cleaned(p) for p, _, _ in u):
                continue
            step = 'pieces of projects already cleaned up'
        if why:
            keeps.append((why, rel))
        else:
            plan.append((step, rel, f['size'], aid))
    order = {s: i for i, s in enumerate(('360p', 'sheets', 'pieces'))}
    plan.sort(key=lambda x: (order[next(k for k in order if x[0].startswith(k))], -x[2]))
    return plan, keeps


def clean(yes=False, now=None):
    """`library --clean`: the list, with sizes; with yes (the owner said it) the files are deleted. Records never."""
    plan, keeps = clean_plan(now)
    total = sum(p[2] for p in plan)
    print(f'-> `library --clean` would delete {len(plan)} file(s), {fmt_size(total)} (nothing is deleted without --yes; '
          f'no record is ever deleted)')
    steps = {}
    for step, rel, size, aid in plan:
        n, b = steps.get(step, (0, 0))
        steps[step] = (n + 1, b + size)
    for step, (n, b) in steps.items():
        print(f'   - {step}: {n} file(s), {fmt_size(b)}')
    if keeps:
        c = Counter(w for w, _ in keeps)
        print('   kept, not deleted: ' + '; '.join(f'{n} ({w})' for w, n in c.most_common()))
    if not yes:
        if plan:
            print('   (to delete exactly this: python run.py library --clean --yes: only after the owner said yes)')
        return 0
    lib = Path(_lib())
    freed, left = 0, []
    for step, rel, size, aid in plan:
        p = lib / rel
        try:
            p.unlink()
            freed += size
        except FileNotFoundError:
            pass
        except OSError:
            left.append(rel)
    mark_missing()
    print(f'-> deleted {len(plan) - len(left)} file(s), freed {fmt_size(freed)}; the records, moments and uses stay')
    if left:
        print(f'   ! {len(left)} file(s) could not be deleted (another program has them open): {left[0]}')
    return freed


def keep(name, on=True):
    """`library --keep <source>`: its files are never deleted by `library --clean` (on=False: as before)."""
    from . import library as libdb
    name = name.strip()
    with libdb.connect(write=True) as con:
        ids = [r[0] for r in con.execute('SELECT id FROM sources WHERE id IN (?, ?, ?, ?, ?)',
                                         (name, f'yt:{name}', f'dm:{name}', f'ia:{name}', f'giphy:{name}'))]
        if not ids:
            like = con.execute("SELECT id FROM sources WHERE lower(title) LIKE ? LIMIT 5", (f'%{name.lower()}%',)).fetchall()
            if len(like) != 1:
                print(f'-> no source "{name}" in the library' + (f' (more than one title has it: '
                      + ', '.join(r[0] for r in like) + ')' if like else ''))
                return 0
            ids = [like[0][0]]
        con.execute('UPDATE sources SET kept = ? WHERE id = ?', (1 if on else 0, ids[0]))
    print(f"-> {ids[0]}: its files {'are never deleted by library --clean now' if on else 'may be cleaned again'}")
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--deep', action='store_true')
    ap.add_argument('--space', action='store_true')
    ap.add_argument('--clean', action='store_true')
    ap.add_argument('--yes', action='store_true')
    ap.add_argument('--keep', metavar='SOURCE')
    ap.add_argument('--unkeep', metavar='SOURCE')
    a = ap.parse_args(argv)
    if a.keep:
        keep(a.keep)
    if a.unkeep:
        keep(a.unkeep, on=False)
    if a.check:
        check(deep=a.deep)
    if a.space:
        space()
    if a.clean:
        clean(yes=a.yes)


if __name__ == '__main__':
    sys.exit(main() or 0)
