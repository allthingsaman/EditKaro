"""Clean-up after your export (0.12.0): free the disk, keep what matters. Nothing is deleted without --yes.

    python run.py cleanup <project>                      what each choice deletes and keeps, with sizes (deletes nothing)
    python run.py cleanup <project> --keep-edit --yes    delete the big files, keep the edit (it can be built again)
    python run.py cleanup <project> --all --yes          delete the whole project except your final video

"Clean up, keep the edit" (the default Claude suggests; settings "cleanup") deletes:
  * the edit copies Resolve used (resolve/media/; on Linux the biggest part, many GB);
  * saved videos (clean.mp4, preview.mp4, the studio's and A/B tests' videos), the check sound, listening tests,
    left-over work folders;
  * your export from Resolve, once the upload video is made from it (final/<project>-final.mov);
  * the B-roll downloads only this video uses (shared ones stay; 010: the library keeps what it learned about the
    deleted ones: where they came from, their moments, where they were used).
  It keeps the plan files (a few MB: transcript, decisions, timeline, B-roll and polish plans, the Resolve files, the
  cleaned voice), so the edit can be built again later: `export --make-copies` makes the copies again; B-roll is
  downloaded again if it is still online.
"Delete the whole project" keeps only the final video (the upload video, else your export), credits.md (who to
credit for the B-roll), project.json and the posting texts (final/post.json, post-texts.json).
Your recordings are never touched: EditKaro never copies, moves or deletes them. After a clean-up the Resolve project
shows its clips as missing (red); Resolve's own project and caches are yours to delete in Resolve (Project Manager).
"""
import argparse
import os
import re
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path

from .common import OUTPUT, die, fmt_size, load_json, project_dir, save_json, settings, within

HEAVY = ['clean.mp4', 'preview.mp4', 'check', 'listening-test', '.render', '.estimate', 'studio/proxy.mp4',
         'studio/proxy.webm', 'abtest']
KEEP_ALL = ('credits.md', 'project.json')


def is_link(p):
    """A symbolic link, or (Windows) a junction: a folder that is only a pointer to another one. Deleting it deletes
    only the pointer, never what it points to."""
    p = Path(p)
    if p.is_symlink():
        return True
    try:
        st = os.lstat(p)
    except OSError:
        return False
    # (Windows: FILE_ATTRIBUTE_REPARSE_POINT with the mount-point tag; Python 3.12+ also has os.path.isjunction)
    return bool((getattr(st, 'st_file_attributes', 0) or 0) & 0x400) and \
        (getattr(st, 'st_reparse_tag', 0) or 0) == 0xA0000003


def size_of(p):
    p = Path(p)
    if is_link(p) or p.is_file():
        try:
            return p.lstat().st_size if is_link(p) else p.stat().st_size
        except OSError:
            return 0
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def _texts(pdir):
    """Every JSON / text file of a project, joined: where its asset ids are written."""
    out = []
    for f in Path(pdir).rglob('*'):
        if f.suffix in ('.json', '.txt', '.md') and f.is_file() and not f.is_symlink():
            try:
                if f.stat().st_size < 20e6:
                    out.append(f.read_text(encoding='utf-8', errors='replace'))
            except OSError:
                pass
    return '\n'.join(out)


def own_assets(pdir, out=None):
    """[(asset id, entry)] of the B-roll library that this project uses and no other project does."""
    from . import assets
    ix = assets.index()
    ids = list(ix.get('assets', {}))
    if not ids:
        return []
    pat = re.compile('"(' + '|'.join(re.escape(i) for i in sorted(ids, key=len, reverse=True)) + ')"')
    mine = set(pat.findall(_texts(pdir)))
    others = set()
    for other in Path(out or OUTPUT).iterdir():
        if other.is_dir() and other.resolve() != Path(pdir).resolve() and (other / 'project.json').exists():
            others |= set(pat.findall(_texts(other)))
    name = Path(pdir).name
    own = []
    for aid in sorted(mine - others):
        a = ix['assets'][aid]
        users = {u.get('project') for u in a.get('used') or []}
        if users - {name}:
            continue                                       # placed by another project (maybe one deleted since)
        own.append((aid, a))
    return own


def asset_path(a):
    from . import assets
    rel = a.get('folder') or a.get('file')
    return assets.library() / rel if rel else None


def real(p):
    """The path in one spelling (1.0.0): Windows' short names (C:\\Users\\RUNNER~1), a junction or a link resolved, so a
    path saved in project.json and the same file found in the folder compare as the same."""
    try:
        return Path(p).resolve()
    except OSError:
        return Path(p)


def plan(pdir, how):
    """[(what, path or asset, bytes)] the clean-up would delete, and [(what, path)] it keeps."""
    pdir = real(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    done = (project.get('resolve') or {}).get('finished') or {}
    upload = real(done['upload']) if done.get('upload') else None
    export = real(done['export']) if done.get('export') else None
    gone, keep = [], []

    def add(what, p):
        if p is not None and (Path(p).exists() or is_link(p)):
            gone.append((what, Path(p), size_of(p), None))

    if how == 'keep_edit':
        add('the edit copies Resolve used', pdir / 'resolve' / 'media')
        for rel in HEAVY:
            add({'clean.mp4': 'the saved video', 'preview.mp4': 'the saved preview', 'check': 'the check sound',
                 'listening-test': 'the listening test', 'abtest': 'the A/B tests\' videos'}.get(rel, 'left-over files'),
                pdir / rel)
        for w in pdir.glob('final/.*-final-work'):
            add('left-over files', w)
        if upload and export and upload != export and upload.exists():
            add('your export from Resolve (the upload video was made from it)', export)
        for p in (upload, export) if upload else (export,):
            if p and p.exists():
                keep.append(('your final video', p))
                break
        keep.append(('the plan files (the edit can be built again)', pdir))
    else:
        final = upload if upload and upload.exists() else export if export and export.exists() else None
        for f in sorted(pdir.iterdir()):
            if f.name in KEEP_ALL:
                keep.append((f.name, f))
            elif f.name == 'final' and not final:
                keep.append(('the final folder (an export there may not be checked yet)', f))   # never a fresh export
            elif f.name == 'final' and final and final.parent == f:
                for g in sorted(f.iterdir()):
                    if g == final:
                        keep.append(('your final video', g))
                    elif g.name in ('post.json', 'post-texts.json'):
                        keep.append((g.name, g))           # 0.13.0: the posting texts (a few KB)
                    else:
                        add('your export from Resolve' if g == export else 'in final/', g)
            else:
                add('the project', f)
        if final and final.parent != pdir / 'final':
            keep.append(('your final video', final))
    for aid, a in own_assets(pdir):
        p = asset_path(a)
        if p and p.exists():
            gone.append(('B-roll downloads only this video uses', p, size_of(p), aid))
    return gone, keep


def report(pdir):
    pdir = Path(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    done = (project.get('resolve') or {}).get('finished')
    print(f'-> clean-up of {pdir.name} (nothing is deleted yet)')
    if not done:
        print('   ! no finished export found yet (python run.py final): after a clean-up the edit in Resolve misses its '
              'clips until the copies are made again')
    suggest = str(settings().get('cleanup', 'keep_edit'))
    for how, title in (('keep_edit', 'Clean up, keep the edit'), ('all', 'Delete the whole project')):
        gone, keep = plan(pdir, how)
        total = sum(g[2] for g in gone)
        print(f"\n   {title}{' (suggested)' if how == suggest else ''}: frees {fmt_size(total)}"
              f"   ->  python run.py cleanup {pdir.name} --{'keep-edit' if how == 'keep_edit' else 'all'} --yes")
        groups = {}
        for what, _, s, _ in gone:
            n, b = groups.get(what, (0, 0))
            groups[what] = (n + 1, b + s)
        for key, (n, b) in sorted(groups.items(), key=lambda kv: -kv[1][1]):
            print(f'     - {key}{f" ({n})" if n > 1 else ""}: {fmt_size(b)}')
        for what, p in keep:
            print(f'     keeps {what}: {p}')
    srcs = [s['path'] for s in project.get('sources') or []]
    if srcs:
        print('\n   Your recordings are never touched: ' + ', '.join(srcs))
    print('   In Resolve: the project stays (its clips show as missing after a clean-up); delete it there if you like '
          '(Project Manager, right-click > Delete).')


def _writable_again(func, path, _exc):
    """rmtree's helper: a read-only file (Windows won't delete one; files copied from a camera card often are) is made
    writable and deleted again; a file another program holds open stays (counted by remove())."""
    try:
        os.chmod(path, os.lstat(path).st_mode | stat.S_IWRITE)     # (only adds "writable": a folder stays open)
        func(path)
    except OSError:
        pass


def remove(p):
    """Delete a file, a folder (with everything in it) or only a link. Never stops halfway: what can't go (Windows: a
    file DaVinci Resolve or a player still has open) is left. -> (bytes freed, [paths left])."""
    p = Path(p)
    before = size_of(p)
    if is_link(p) or p.is_file():
        try:
            p.unlink()                                     # a link (resolve/media shared with another project): only it
        except FileNotFoundError:
            pass
        except PermissionError:
            try:                                           # (read-only on Windows)
                os.chmod(p, os.lstat(p).st_mode | stat.S_IWRITE)
                p.unlink()
            except OSError:
                return 0, [p]
        except OSError:
            return 0, [p]
        return before, []
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=_writable_again)
    else:
        shutil.rmtree(p, onerror=_writable_again)
    if not p.exists() and not is_link(p):
        return before, []
    left = [f for f in p.rglob('*') if f.is_file()] or [p]
    return max(0, before - size_of(p)), left


def run(pdir, how, quiet=False):
    """Delete what plan() lists. -> bytes freed. On Windows a file another program holds open (DaVinci Resolve keeps
    the clips of an open project open) can't be deleted: it is skipped, everything else goes, and the owner is told to
    close Resolve and run it again (0.14.0; before, the clean-up stopped halfway with an error)."""
    from . import assets
    pdir = Path(pdir).resolve()
    gone, keep = plan(pdir, how)
    lib = assets.library().resolve()
    finals = [real(p) for what, p in keep if what == 'your final video']
    freed, left = 0, []
    for what, p, s, aid in gone:
        p = Path(p)
        inside = p.parent.resolve() / p.name if is_link(p) else p.resolve()
        if not (within(inside, pdir) or within(inside, lib)):
            continue                                       # (never anything outside the project and the library)
        if any(f == inside or within(f, inside) for f in finals):
            continue                                       # 1.0.0: never the final video, nor a folder holding it
        got, stays = remove(p)                             # 010: a B-roll download's record, map and uses stay in
        freed += got                                       # the library (a later video fetches it again)
        left += stays
    try:                                                   # 010 phase 2: the library's file list says what is gone now
        from . import library_files
        library_files.mark_missing()
    except Exception as e:                                 # (never stops a clean-up; a test never opens his library)
        if e.__class__.__name__ == 'NotInTests':
            raise
    project = load_json(pdir / 'project.json', {}) or {}
    project.setdefault('cleaned', []).append({'how': how, 'at': datetime.now().isoformat(timespec='seconds'),
                                              'freed': freed, **({'left': len(left)} if left else {})})
    if how == 'keep_edit':
        timeline = load_json(pdir / 'timeline.json')
        if timeline:                                       # the copies are gone: export makes them again when asked
            for m in timeline.get('media', {}).values():
                if m.get('edit_copy') and not os.path.exists(m['edit_copy']):
                    m['edit_copy'] = None
            save_json(pdir / 'timeline.json', timeline)
    save_json(pdir / 'project.json', project)
    if not quiet:
        print(f'-> freed {fmt_size(freed)}' + (f'; kept the plan files: the edit can be built again '
                                               f'(python run.py export {pdir.name} --make-copies)'
                                               if how == 'keep_edit' else ''))
    if left:
        print(f'   ! {len(left)} file(s) could not be deleted: another program has them open (DaVinci Resolve keeps the '
              f'clips of an open project open, a video player its video). Close Resolve (and any player), then run the '
              f'same command again. For example: {left[0]}')
    return freed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--keep-edit', dest='how', action='store_const', const='keep_edit', help='delete the big files only')
    g.add_argument('--all', dest='how', action='store_const', const='all', help='delete everything but the final video')
    ap.add_argument('--yes', action='store_true', help='really delete (the owner said yes)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if not a.how or not a.yes:
        report(pdir)
        if a.how and not a.yes:
            print('\n(add --yes to delete: only after the owner said yes)')
        return 0
    run(pdir, a.how)
    return 0


if __name__ == '__main__':
    sys.exit(main())
