"""Posting the finished video (0.13.0): the texts, the chapters, and the hand-off to PostKaro.

    python run.py post <project> --check     check Claude's texts (final/post-texts.json): lengths, chapters
    python run.py post <project>             write final/post.json for PostKaro and open PostKaro (the "Post it" link)
    python run.py post <project> --teaser "<ClipKaro project folder>"   add the Instagram teaser (after YouTube)

The owner's plan (2026-11-26): the long video goes to **YouTube** (a normal video) and his **Facebook Page** (a normal
Page video); **Instagram** gets a short vertical **teaser** made by ClipKaro from the finished video (a strong moment,
or a few from different parts), with "watch the full video on YouTube" and the link. Instagram's teaser goes out only
after the YouTube video is public, so its link works: PostKaro holds it until then.

Claude writes final/post-texts.json (in the owner's language, Hinglish in Roman letters unless he says otherwise):
    {"youtube": {"title": "... (at most 100 characters)", "description": "a few lines", "tags": ["..."]},
     "facebook": {"text": "..."},
     "chapters": [{"at": "L1", "title": "..."}, {"at": "L23", "title": "..."}, ...],
     "teaser": {"instagram": "a hook line ... Full video on YouTube: {youtube_link}"}}
`at` is a line of the transcript (takes.txt / transcript.txt numbers); EditKaro turns it into the time in the finished
video (the first chapter is always 0:00; YouTube needs at least 3, each at least 10 s long). The description gets the
chapters and credits.md's "For the video description" block (who owns the clips shown) added below it.
2.0.0: when the critic scored EditKaro's edit under settings "min_score" (9.5), `post` says so in a line (you may have
fixed its list in Resolve); it never stops posting.
(Finding PostKaro and asking it for the link: copied from ClipKaro's clipper/post.py, same owner, MIT licence.)
"""
import argparse
import json
import os
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from .common import die, fmt_ts, load_json, project_dir, rate, save_json, update_project

TITLE_MAX = 100              # YouTube's limit
DESC_MAX = 5000              # YouTube's limit (characters)
TAGS_MAX = 500               # YouTube: all tags together
CHAPTER_MIN_S = 10.0         # YouTube: every chapter at least 10 s (the last one to the end of the video)
CHAPTERS_MIN = 3             # YouTube: at least 3 (the first at 0:00)
LINK = '{youtube_link}'      # replaced by PostKaro with the long video's YouTube link


def chapter_ts(t, total):
    """YouTube's time format: 0:00, 12:34, or 1:02:03 for a video over an hour."""
    t = int(t)
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f'{h}:{m:02d}:{s:02d}' if total >= 3600 else f'{m}:{s:02d}'


def line_times(pdir, timeline):
    """{'L12': start second in the finished edit} for every line the edit keeps (the cold open, when there is one,
    plays first: everything else is later by its length)."""
    from .polish import _lines
    _, rows = _lines(pdir, timeline)
    from .timeline import later                         # (1.1.1: and its TV break; EK-040: and the stops before it)
    return {f"L{r[0]['n']}": later(timeline, r[2]) for r in rows}


def chapters(pdir, timeline, wanted, total):
    """-> ([(seconds, title)], problems)."""
    at = line_times(pdir, timeline)
    out, problems = [], []
    for k, c in enumerate(wanted or []):
        key = str(c.get('at', '')).strip().upper().replace(' ', '')
        title = str(c.get('title') or '').strip()
        if not title:
            problems.append(f'chapter {k + 1}: no title')
            continue
        if k == 0:
            out.append((0.0, title))                    # the first chapter starts the video
            continue
        if key not in at:
            problems.append(f'chapter "{title}": {c.get("at")} is not a line the edit keeps (use an L-number from '
                            'takes.txt / transcript.txt)')
            continue
        out.append((at[key], title))
    if wanted and len(out) < CHAPTERS_MIN:
        problems.append(f'{len(out)} chapter(s): YouTube shows chapters only with at least {CHAPTERS_MIN}')
    for (a, ta), (b, _) in zip(out, out[1:] + [(total, None)]):
        if b - a < CHAPTER_MIN_S:
            problems.append(f'chapter "{ta}" is {b - a:.0f} s long: YouTube needs at least {CHAPTER_MIN_S:.0f} s')
    if any(b <= a for (a, _), (b, _) in zip(out, out[1:])):
        problems.append('the chapters are not in the order of the video')
    return out, problems


def texts(pdir, timeline, total):
    """-> (the texts PostKaro gets, problems). total: the finished video's length (s)."""
    pdir = Path(pdir)
    from .fixword import still
    still(pdir)                                          # EK-033: a corrected word is right here too
    t = load_json(pdir / 'final' / 'post-texts.json')
    if not t:
        return None, [f'no final/post-texts.json yet: Claude writes it (python run.py post {pdir.name} -h)']
    problems = []
    yt = t.get('youtube') or {}
    title = str(yt.get('title') or '').strip()
    if not title:
        problems.append('youtube.title is empty')
    elif len(title) > TITLE_MAX:
        problems.append(f'youtube.title is {len(title)} characters (YouTube allows {TITLE_MAX})')
    if re.search(r'[<>]', title + str(yt.get('description') or '')):
        problems.append('YouTube refuses "<" and ">" in titles and descriptions')
    chs, cp = chapters(pdir, timeline, t.get('chapters'), total)
    problems += cp
    credit = ''
    cm = (pdir / 'credits.md')
    if cm.exists():
        m = re.search(r'## For the video description\s*\n(.+?)(\n## |\Z)', cm.read_text(encoding='utf-8'), re.S)
        credit = m.group(1).strip() if m else ''
    from .fun import description_credits                # EK-041: the makers of the music ask for one line each
    credit = '\n'.join(x for x in (credit, description_credits(pdir)) if x)
    parts = [str(yt.get('description') or '').strip()]
    if chs:
        parts.append('\n'.join(f'{chapter_ts(a, total)} {ti}' for a, ti in chs))
    if credit:
        parts.append(credit)
    desc = '\n\n'.join(p for p in parts if p)
    if len(desc) > DESC_MAX and credit:                 # EK-032: a documentary's many pictures: their titles go first
        from .oldsources import short_credits
        desc = '\n\n'.join(p for p in [*parts[:-1], short_credits(credit)] if p)
    if len(desc) > DESC_MAX:
        problems.append(f'the YouTube description is {len(desc)} characters with the chapters and credits '
                        f'(YouTube allows {DESC_MAX})')
    tags = [str(x).strip() for x in yt.get('tags') or [] if str(x).strip()]
    if sum(len(x) + 1 for x in tags) > TAGS_MAX:
        problems.append(f'the tags are longer than YouTube allows ({TAGS_MAX} characters together)')
    fb = str((t.get('facebook') or {}).get('text') or '').strip() or '\n\n'.join(p for p in (title, parts[0], credit) if p)
    if credit and credit not in fb:
        fb = f'{fb}\n\n{credit}'
    teaser = str((t.get('teaser') or {}).get('instagram') or '').strip()
    if teaser and LINK not in teaser:
        problems.append(f'teaser.instagram should say where the full video is: put {LINK} in it (PostKaro fills in '
                        'the YouTube link)')
    return {'youtube': {'title': title, 'description': desc, 'tags': tags}, 'facebook': {'text': fb},
            'teaser': {'instagram': teaser}, 'chapters': [[round(a, 2), ti] for a, ti in chs]}, problems


# ---------------------------------------------------------------- PostKaro (from ClipKaro's clipper/post.py)

def install_line():
    """The line `install.py` prints about PostKaro (1.0.0, as ClipKaro 3.1)."""
    if postkaro_app():
        return '[ok] PostKaro (the posting app) is installed: a finished video goes to YouTube and Facebook from it'
    return ('-> PostKaro (the posting app, optional) is not installed. It posts your finished video to YouTube and your '
            'Facebook Page, and its Instagram teaser after it: say "install PostKaro" in Claude Code to add it '
            '(https://github.com/allthingsaman/PostKaro).')


def postkaro_app():
    """PostKaro's app.json (where it is installed, its port), or None when it isn't installed."""
    if os.environ.get('POSTKARO_HOME'):
        f = Path(os.environ['POSTKARO_HOME']) / 'app.json'
    elif os.name == 'nt':
        f = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'postkaro' / 'app.json'
    elif sys.platform == 'darwin':
        f = Path.home() / 'Library' / 'Application Support' / 'postkaro' / 'app.json'
    else:
        f = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'postkaro' / 'app.json'
    info = load_json(f)
    if not info or not (Path(info.get('path', '')) / 'run.py').exists():
        return None
    return info


def link_from_postkaro(app, kit):
    """Ask PostKaro to add the post kit and give its link (it starts its helper if needed)."""
    root = Path(app['path'])
    py = root / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    exe = [str(py)] if py.exists() else [sys.executable]
    try:
        r = subprocess.run([*exe, str(root / 'run.py'), 'link', str(kit)], capture_output=True, text=True,
                           timeout=120, encoding='utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)
    for line in reversed(r.stdout.strip().splitlines()):
        try:
            j = json.loads(line)
            return j.get('link'), None if j.get('ok') else 'PostKaro did not start'
        except ValueError:
            continue
    return None, (r.stderr or r.stdout).strip()[-400:]


# ---------------------------------------------------------------- the post kit

def _probe_len(path):
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        return float(r.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def edit_length(pdir):
    plan = load_json(Path(pdir) / 'resolve' / 'edit.json') or {}
    if plan.get('frames_total'):
        return float(Fraction(plan['frames_total']) / rate(plan['fps']))
    return None


def version():
    from .common import ROOT
    m = re.search(r'^## (\d+\.\d+\.\d+)', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M)
    return m.group(1) if m else ''


def kit(pdir, teaser=None):
    """Write final/post.json (PostKaro's post kit). -> (its path or None, problems, notes)."""
    pdir = Path(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    r = project.get('resolve') or {}
    done = r.get('finished') or {}
    upload = Path(done['upload']) if done.get('upload') else None
    if not upload or not upload.exists():
        return None, [f'no upload video yet: export in Resolve, then  python run.py final {pdir.name}'], []
    timeline = load_json(pdir / 'timeline.json')
    total = _probe_len(upload) or float(done.get('seconds') or 0)
    t, problems = texts(pdir, timeline, total)
    notes = []
    edit = edit_length(pdir)
    if edit and t and t['chapters'] and abs(edit - total) > 1.0:
        notes.append(f'the video you exported is {fmt_ts(total)}, the edit EditKaro made {fmt_ts(edit)}: the chapter times '
                     'come from EditKaro\'s edit, so check them in the description (you changed the timing in Resolve)')
    teaser = Path(teaser).expanduser().resolve() if teaser else (Path(r['teaser']) if r.get('teaser') else None)
    if teaser and not teaser.exists():
        problems.append(f'no such teaser file: {teaser}')
    if problems:
        return None, problems, notes
    yt, fb = t['youtube'], t['facebook']
    clips = [{'id': 1, 'kind': 'long', 'platforms': ['youtube', 'facebook'], 'file': str(upload),
              'duration': round(total, 3), 'title': yt['title'], 'caption': fb['text'],
              'note': notes[0] if notes else None,
              'text': {'youtube': {'title': yt['title'], 'description': yt['description'], 'tags': yt['tags']},
                       'facebook': {'caption': fb['text']}}}]
    if teaser:
        cap = t['teaser']['instagram'] or f"{yt['title']}\n\nFull video on YouTube: {LINK}"
        clips.append({'id': 2, 'platforms': ['instagram'], 'after': {'clip': 1, 'platform': 'youtube'},
                      'file': str(teaser), 'duration': _probe_len(teaser), 'title': f"Teaser: {yt['title']}"[:100],
                      'caption': cap, 'text': {'instagram': {'caption': cap}}})
        r['teaser'] = str(teaser)
        update_project(pdir, {'resolve': {**((load_json(pdir / 'project.json', {}) or {}).get('resolve') or {}), **r}})
    out = pdir / 'final' / 'post.json'
    save_json(out, {'postkit': 1, 'made_by': f'EditKaro {version()}'.strip(), 'project': pdir.name,
                    'title': project.get('title') or pdir.name, 'source': {}, 'clips': clips})
    # 1.0.0: the video's brand, where PostKaro looks for it (kit.json next to the post kit, as ClipKaro 2.16 writes it),
    # so the video goes to the accounts named like the brand when nobody picked others
    from .brand import choose
    b, _ = choose(pdir)
    side = pdir / 'final' / 'kit.json'
    if b:
        save_json(side, {'brand': b['name'], 'made_by': 'EditKaro'})
        notes.append(f"brand {b['name']}: PostKaro picks the accounts named like it")
    elif side.exists():
        side.unlink()
    from .critic import score_warning                     # 2.0.0: under the bar, a warning; it never stops posting
    warn = score_warning(pdir)
    if warn:
        notes.append(warn)
    return out, [], notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='only check final/post-texts.json')
    ap.add_argument('--teaser', default=None, help='the Instagram teaser (a vertical clip ClipKaro made)')
    ap.add_argument('--no-link', action='store_true', help='write post.json, don\'t ask PostKaro for the link')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.check:
        done = ((load_json(pdir / 'project.json', {}) or {}).get('resolve') or {}).get('finished') or {}
        total = _probe_len(done['upload']) if done.get('upload') else (edit_length(pdir) or 0)
        t, problems = texts(pdir, load_json(pdir / 'timeline.json'), total or 0)
        for pr in problems:
            print(f'PROBLEM: {pr}')
        if t and not problems:
            print(f"-> the texts are good: title {len(t['youtube']['title'])} characters, {len(t['chapters'])} chapters, "
                  f"description {len(t['youtube']['description'])} characters"
                  + (', the teaser caption carries the link' if t['teaser']['instagram'] else ', no teaser caption'))
            for at, ti in t['chapters']:
                print(f'   {chapter_ts(at, total or 0)} {ti}')
        return 1 if problems else 0
    out, problems, notes = kit(pdir, a.teaser)
    for pr in problems:
        print(f'PROBLEM: {pr}')
    if not out:
        return 1
    from . import morevideos
    for n in [*notes, *(morevideos.message(pdir) if (morevideos.stream_of(pdir)[1] or 1) > 1 else [])]:      # EK-046: from the same stream as another one
        print(f'   ! {n}')
    k = load_json(out)
    print(f"-> {out}: the long video for YouTube and Facebook"
          + (', the teaser for Instagram (after the YouTube video, with its link)' if len(k['clips']) > 1 else
             '; no Instagram teaser yet (make it with ClipKaro, then: --teaser "<its file>")'))
    if a.no_link:
        return 0
    app = postkaro_app()
    if not app:
        print('   PostKaro is not installed: tell Claude "install PostKaro" (https://github.com/allthingsaman/PostKaro, '
              'its README says how)')
        return 0
    link, err = link_from_postkaro(app, out)
    print(f'-> Post it: {link}' if link else f'   ! PostKaro did not give a link ({err})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
