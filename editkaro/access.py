"""May Claude's helpers write where an edit needs it? (EK-020)

    python run.py access             the folders an edit works in, and which ones Claude Code would stop at with a question
    python run.py access --allow     put them into this computer's own permission file (after your yes)

A long edit runs while you are away. A helper (a judge, the critic) that may not save its answer stops at a permission
question nobody sees, and the edit waits for hours. That happened when EditKaro's material moved to another drive: Claude Code
lets a file be changed only when both its path here and the place it really is (behind the link) are allowed
(code.claude.com/docs/en/permissions).

The file is .claude/settings.local.json in this folder (private, never on GitHub). Only EditKaro's own folders are ever
added: output/ and styles/ (read and change), the B-roll library (read). Nothing in it is taken out, and a rule that forbids
something stays and wins. install.py does this at the setup.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from . import common

LOCAL = Path('.claude') / 'settings.local.json'


def folders():
    """[(what it is, the folder as EditKaro names it, may it be changed)] an edit works in."""
    from .assets import library
    out = [('your edits', common.OUTPUT, True), ('the style cards', common.ROOT / 'styles', True),
           ('the B-roll library', common.CACHE, False)]
    if common.CACHE.resolve() not in [library().resolve(), *library().resolve().parents]:     # "asset_library" elsewhere
        out.append(('the B-roll library\'s videos', library(), False))
    return out


def pattern(path):
    """A folder as Claude Code's rules write it: "/output/**" inside this folder (from its root), else "//d/EditKaro/**"."""
    path = Path(path)
    try:
        inside = path.relative_to(common.ROOT).as_posix()
        return f'/{inside}/**'
    except ValueError:
        p = path.as_posix()
        return f'//{p[0].lower()}{p[2:]}/**' if p[1:2] == ':' else f'/{p}/**'


def _covers(rule, want):
    """Is the wanted rule ("Edit(//d/EditKaro/output/**)") inside this one ("Edit(//d/EditKaro/**)", "Edit")?"""
    if rule in (want, want.split('(')[0]):
        return True
    if not rule.endswith('/**)') or rule.split('(')[0] != want.split('(')[0]:
        return False
    inside, whole = (os.path.normcase(r.split('(')[1][:-3]) for r in (want, rule))
    return inside.startswith(whole)


def _permissions(root=None, home=None):
    """What is allowed so far: (rules, extra folders) of the project's and your own Claude Code settings."""
    root, home = Path(root or common.ROOT), Path(home or Path.home())
    rules, extra = [], []
    for f in (root / '.claude' / 'settings.json', root / LOCAL, home / '.claude' / 'settings.json'):
        try:
            p = json.loads(f.read_text(encoding='utf-8-sig')).get('permissions') or {}
        except (OSError, ValueError, AttributeError):           # (not there, or a mistake in it: nothing allowed by it)
            continue
        # (a rule "/output/**" in your own settings means a folder next to THAT file, not this one)
        rules += [r for r in p.get('allow') or [] if f.parent.parent == root or '(/' not in r or '(//' in r]
        extra += p.get('additionalDirectories') or []
    return rules, extra


def missing(places=None, root=None, home=None):
    """(rules, extra folders) an edit needs and that are not allowed yet."""
    rules, extra = _permissions(root, home)
    known = [Path(x).expanduser() for x in extra]
    need, dirs = [], []
    for _what, path, change in folders() if places is None else places:
        path = Path(path)
        real = path.resolve()
        for p in dict.fromkeys((path, real)):                   # both the link and the place behind it
            for kind in ('Read', 'Edit') if change else ('Read',):
                r = f'{kind}({pattern(p)})'
                if r not in need and not any(_covers(have, r) for have in rules):
                    need.append(r)
        if common.ROOT not in [real, *real.parents] and not any(k.resolve() in [real, *real.parents] for k in known + dirs):
            dirs.append(real)
    return need, [str(d) for d in dirs]


def allow(need, dirs, root=None):
    """Add them to the private file, everything else in it kept. -> the file, or None when it can't be read as it is."""
    f = Path(root or common.ROOT) / LOCAL
    try:
        cfg = json.loads(f.read_text(encoding='utf-8-sig')) if f.exists() else {}
        p = cfg.setdefault('permissions', {})
        p['allow'] = [*(p.get('allow') or []), *need]
        p['additionalDirectories'] = [*(p.get('additionalDirectories') or []), *dirs]
    except (OSError, ValueError, AttributeError, TypeError):
        return None                                             # (a file with a mistake in it is never written over)
    f.parent.mkdir(exist_ok=True)
    common.save_json(f, cfg)
    return f


def setup():
    """install.py's step."""
    need, dirs = missing()
    f = allow(need, dirs) if need or dirs else common.ROOT / LOCAL
    if f is None:
        print(f'[!] {LOCAL.as_posix()} could not be read (a comma too many?): Claude\'s helpers may stop at permission questions')
    else:
        print("[ok] Claude's helpers may save their answers in EditKaro's own folders (output, styles)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--allow', action='store_true', help='add what is missing to .claude/settings.local.json')
    ap.add_argument('--setup', action='store_true', help='(install.py) the same, in one line')
    a = ap.parse_args()
    if a.setup:
        setup()
        return 0
    need, dirs = missing()
    if not need and not dirs:
        print("-> Claude's helpers may write where an edit needs it: no permission question will stop them there")
        return 0
    if a.allow:
        f = allow(need, dirs)
        if f is None:
            common.die(f'{LOCAL.as_posix()} could not be read (a comma too many?): nothing changed')
        print(f'-> allowed on this computer ({LOCAL.as_posix()}): ' + ', '.join(dirs + need))
        print('   Helpers started from now on have it; if one still asks, open a new Claude Code window')
        return 0
    print("! A helper would stop at a permission question here, and wait for you:")
    for what, path, change in folders():
        n, d = missing([(what, path, change)])
        if n or d:
            real = Path(path).resolve()
            print(f'   - {what}: {path}' + (f' (really {real})' if real != Path(path) else '') +
                  (': read and change' if change else ': read'))
    print('   With your yes:  python run.py access --allow   (only these folders, only on this computer)')
    return 1


if __name__ == '__main__':
    sys.exit(main())
