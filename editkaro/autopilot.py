"""EK-042 "autopilot": one word, and EditKaro decides everything itself and hands over the finished video.

    "edit this stream, 10 to 15 minutes: <link>"          a stream goes on autopilot by itself (his rule, 27 Dec 2026)
    "edit this video on autopilot: <path>"                any other video: only with the word

    python run.py autopilot <project>                     on or off, and what was decided so far
    python run.py autopilot <project> --on | --off        his word ("autopilot") | "ask me", "show me the list first"
    python run.py autopilot <project> --decided "<what>" --why "<why>" [--change "<what he says to change it>"]
                                                          one decision he would have been asked about, written down
    python run.py autopilot <project> --check             may the finished video be saved? (every check done on this very edit)
    python run.py autopilot <project> --report            the message he gets at the end

It leaves out the questions, never the checks: the critic, the viewer of a gaming video, `qa` and the storyboard are made as always, and
`render` refuses while one of them is missing or was made for an older edit. Every yes that EditKaro gave itself is written down as its own
("by": "autopilot"), so it never counts as his taste when it learns.
What it never decides, also on autopilot: deleting something, posting or uploading, money, a licence or a login, a rule for the next videos,
the blur of his room. A private thing (a phone number, an address, a password, a bank or account page) goes out of the video.
The way back: settings.json "autopilot": "streams" (default) | true (every video) | false (only when he says the word).
"""
import argparse
import datetime
from pathlib import Path

from .common import OUTPUT, die, fmt_ts, load_json, project_dir, save_json, settings, update_project

OPEN_SHOWN = 6                 # so many of the critic's open points in the message; the storyboard has them all


def path_of(pdir):
    return Path(pdir) / 'autopilot.json'


def on(pdir=None, project=None):
    """Does this video go through without questions? Its own word first (project.json "autopilot"), then the setting."""
    p = project if project is not None else (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    if isinstance(p.get('autopilot'), bool):
        return p['autopilot']
    want = settings().get('autopilot', 'streams')
    if isinstance(want, bool):
        return want
    return str(want).lower() in ('streams', 'stream') and bool(p.get('stream') or p.get('stream_whole'))


def rows(pdir):
    """What was decided for him, the stream's own list first: [{'step', 'what', 'why', 'change', 'at'}]."""
    pdir, before = Path(pdir), []
    whole = ((load_json(pdir / 'project.json', {}) or {}).get('stream') or {}).get('from')
    if whole and (OUTPUT / whole).is_dir() and OUTPUT / whole != pdir:
        before = (load_json(path_of(OUTPUT / whole), {}) or {}).get('decided') or []
        before = [r for r in before if r.get('video') in (None, pdir.name)]
    return before + ((load_json(path_of(pdir), {}) or {}).get('decided') or [])


def decided(pdir, what, why='', change='', step='', alone=False, **more):
    """One decision written down; the same step's same thing again replaces the older one (alone: everything of that step, for the same video:
    a stream can hold two, EK-046)."""
    doc = load_json(path_of(pdir), {}) or {}
    row = {'step': step, 'what': str(what).strip().rstrip('.'), 'why': str(why).strip().rstrip('.'), 'change': str(change).strip(),
           'at': datetime.datetime.now().isoformat(timespec='seconds'), **more}
    other = lambda r: bool(r.get('video') and row.get('video') and r['video'] != row['video'])
    doc['decided'] = [r for r in doc.get('decided') or [] if r['step'] != row['step'] or other(r) or not alone and r['what'] != row['what']] + [row]
    save_json(path_of(pdir), doc)
    return row


def sign(pdir, note):
    """What a yes is stored with: {'by': 'autopilot'} when EditKaro gave it to itself, {} for his own words."""
    return {'by': 'autopilot'} if not str(note or '').strip() and on(pdir) else {}


# ---------------------------------------------------------------- the checks

def missing(pdir, timeline=None):
    """What has to happen before the finished video may be saved ([] = ready)."""
    from . import critic, fun, modes, opening, storyboard, strangers
    pdir = Path(pdir)
    timeline = timeline or load_json(pdir / 'timeline.json')
    if not timeline:
        return [f'there is no edit yet: python run.py cut {pdir.name}']
    out, name = [], pdir.name
    full = storyboard.full_edit(timeline)
    looked = full and modes.value(pdir, 'critic', settings()) is not False      # EK-048: the wish, the setting, or the mode: basic has no critic
    if looked and not (load_json(pdir / 'critic' / 'fixes.json', {}) or {}).get('final'):
        out.append(f'the critic has not finished: python run.py critic {name}')
    if full and critic.looks(pdir) and (looked or modes.decided(pdir, 'viewer_looks')[1] == 'video'):
        if fun.entertaining(pdir) and timeline.get('gaming') and not strangers.watched(pdir):
            out.append('nobody watched it as a stranger: ' + (f'python run.py critic {name} writes what the editkaro-viewer helpers read' if strangers.on(pdir) else 'one editkaro-viewer helper') + ' (the polish skill, 2b)')
    if full and opening.waits(pdir):                        # EK-052
        out.append(f'nobody looked whether something is seen in every part of its opening: python run.py stream {name} --opening')
    qa = load_json(pdir / 'qa.json', {}) or {}
    if qa.get('sig') != storyboard.sig(timeline):
        out.append(f'the automatic checks are missing or older than this edit: python run.py together {name} (or qa {name})')
    elif qa.get('fail'):
        out.append(f"{qa['fail']} thing(s) to repair first (qa.txt)")
    if storyboard.status(pdir, timeline) not in ('approved', 'not needed', 'off'):
        out.append(f'the storyboard of this edit: python run.py storyboard {name}, then --approve')
    return out


def gate(pdir, timeline):
    """None when `render` may go on; on autopilot nobody else would notice a check that was left out."""
    if not on(pdir) or not (left := missing(pdir, timeline)):
        return None
    return '\n  - '.join(['AUTOPILOT: nobody looks at this video before you do, so no check may be missing:', *left]) + \
        '\n(or save it anyway: the same command with --anyway)'


# ---------------------------------------------------------------- the message at the end

def video_file(pdir):
    """The saved video, or None."""
    return next((p for p in (Path(pdir) / 'preview.mp4', Path(pdir) / 'clean.mp4') if p.is_file()), None)


def marks(pdir):
    """EK-053: the two marks of a video made to entertain, each by its name, and where it loses most while the fun is under the bar: {'line', 'under', 'places':
    [{'t' (finished video), 'what'}], 'since': how much of what they named is changed since, in words}; None for every other video."""
    from . import critic, funscore
    from .timeline import later
    fun = funscore.of(pdir)
    if not fun:
        return None
    clean, timeline = critic.owner_score(pdir), load_json(Path(pdir) / 'timeline.json') or {}
    line = (f"Clean edit {clean['total']:.1f} of 10, fun {fun['total']:.1f} of 10" if clean else f"Fun {fun['total']:.1f} of 10") + f" ({fun['people']} watched it)"
    under = fun['under'] or bool(clean and clean['under'])
    return {'line': line + (f", and I aim for {fun['min']:g} in both" if under else ''), 'under': fun['under'], 'agree': funscore.told_agreement(pdir),
            'since': funscore.since(fun) if fun['under'] else '', 'places': [{'t': later(timeline, x['t']), 'what': x['what']} for x in fun['places']] if fun['under'] else []}


def unsure(pdir, timeline=None):
    """What EditKaro is not sure about, a line each (the message and the watch page say the same)."""
    from . import bgblur, critic, storyboard, unclear
    from .timeline import later
    pdir = Path(pdir)
    timeline, more = timeline or load_json(pdir / 'timeline.json') or {}, []
    if not timeline:
        return more
    if (s := critic.owner_score(pdir)) and not s['fun']:      # (EK-053: with a fun mark both stand at the top: marks())
        more.append(f"The critic gives it {s['total']:.1f} of 10" + (f", under the {s['min']:g} I aim for" if s['under'] else ''))
    if storyboard.full_edit(timeline):
        listed = critic.owner_list(pdir)
        more += [f'At {fmt_ts(later(timeline, t))}: {x}' for t, x in listed if not x.startswith(critic.CHANGED)][:OPEN_SHOWN]
        if after := [f'{x[len(critic.CHANGED):]} ({fmt_ts(later(timeline, t))})' for t, x in listed if x.startswith(critic.CHANGED)][:OPEN_SHOWN]:
            more.append('Put right after the critic had looked for the last time, so no critic saw it again: ' + '; '.join(after))
    hard = [r for r in (load_json(unclear.path_of(pdir), {}) or {}).get('rows') or [] if not r.get('answer')]
    if hard:
        more.append(f'{len(hard)} word(s) were hard to hear and stay as I heard them: say "ask me the unclear words"')
    if bgblur.open_question(pdir, timeline):
        more.append('The room behind you is as you recorded it: "blur the room" changes that')
    return more


def report(pdir, timeline=None):
    """The lines he gets with the finished video."""
    from . import lookfirst, modes, morevideos, storyboard
    from .timeline import later
    pdir = Path(pdir)
    p, timeline = load_json(pdir / 'project.json', {}) or {}, timeline or load_json(pdir / 'timeline.json') or {}
    if not timeline:
        return [f'There is no edit of {pdir.name} yet.']
    title = p.get('video_name') or p.get('title') or pdir.name
    whole = float((p.get('sources') or [{}])[0].get('stream_s') or 0) if p.get('stream') else 0.0
    source = f', from your {fmt_ts(whole)} stream' if whole else ''
    f = video_file(pdir)
    out = [f"**{title}** is {'ready' if f else 'edited'}: {fmt_ts(later(timeline, float(timeline['duration'])))}{source}.",
           f'The video: {f.resolve()}' if f else 'The video file is not saved yet.']
    if two := marks(pdir):                                  # EK-053
        out.append(two['line'] + '.')
        out += [two['since'] + '.'] if two['since'] else []
        out += ['It loses most of its fun here:', *(f"- {fmt_ts(x['t']).split('.')[0]}: {x['what']}" for x in two['places'])] if two['places'] else []
        out += [two['agree'] + '.'] if two['agree'] else []
    if said := modes.line(pdir, p):                         # EK-048: how much work went in, and the word for more
        out.append(said)
    left = missing(pdir, timeline)
    out += [f'Not checked: {x}' for x in left]
    if more := morevideos.message(pdir):                    # EK-046: another video in this stream, or how this one compares with the first
        out += ['', *more]
    got = lookfirst.rows(pdir, timeline)
    if got:
        out += ['', '**Look at this before you upload:**', *(f'- {lookfirst.line(r)}' for r in got)]
    done = rows(pdir)
    if done:
        out += ['', '**What I decided for you:**']
        out += [f"{k}. {r['what']}" + (f" ({r['why']})" if r['why'] else '') + (f". To change it: \"{r['change']}\"" if r['change'] else '')
                for k, r in enumerate(done, 1)]
    if more := unsure(pdir, timeline):
        out += ['', '**What I am not sure about:**', *(f'- {x}' for x in more)]
    board = storyboard.page_paths(pdir, False)[0]
    out += ['', *([f'Every moment as a picture: {board.resolve()}'] if board.exists() else []),
            'Change anything with its time ("3:12: no meme there"), or say "ask me" and the next one goes step by step.']
    (pdir / 'autopilot.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    return out


def main():
    ap = argparse.ArgumentParser(prog='run.py autopilot', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--on', action='store_true', help='he said "autopilot"')
    g.add_argument('--off', action='store_true', help='he wants to be asked in this video')
    g.add_argument('--decided', metavar='WHAT', help='write down one thing you decided for him')
    g.add_argument('--check', action='store_true', help='is every check done on this edit?')
    g.add_argument('--report', action='store_true', help='the message he gets with the finished video')
    ap.add_argument('--why', default='')
    ap.add_argument('--change', default='', help='what he says to change it')
    ap.add_argument('--step', default='', help='where: plan, scenes, storyboard ...')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.on or a.off:
        update_project(pdir, {'autopilot': bool(a.on)})
        print(f'-> {pdir.name}: ' + ('autopilot. No questions; decide, write each decision down (--decided), and keep every check'
                                     if a.on else 'step by step, with your questions as always'))
        return
    if a.decided:
        if not a.why:
            die('--why "<the reason in a few plain words>": he reads it')
        r = decided(pdir, a.decided, a.why, a.change, a.step)
        print(f"-> written down: {r['what']} ({r['why']})")
        return
    if a.check:
        from . import funquiet
        left = missing(pdir)
        print('-> ready: every check was made on this very edit' if not left else 'NOT READY:\n  - ' + '\n  - '.join(left))
        if quiet := funquiet.left_line(pdir, load_json(pdir / 'timeline.json') or {}):
            print(f'to know (nothing waits for it): {quiet}')
        raise SystemExit(1 if left else 0)
    if a.report:
        print('\n'.join(report(pdir)))
        from . import morevideos, watchpage
        if watchpage.wanted() and video_file(pdir):          # EK-044: the finished video with a button for every place, and his feedback box
            print('\n' + '\n'.join(watchpage.show([pdir])[0]))
            print(f'(Claude: send the message with both, then in the background: python run.py watch {pdir.name} --open)')
        for x in morevideos.to_do(pdir):
            print(f'(Claude: {x})')
        from . import funcare                                # EK-054: the video is done: a week's care for the shelves of film lines, half an hour after the last command
        funcare.beside()
        return
    print(f"{pdir.name}: autopilot is {'on' if on(pdir) else 'off'}")
    for k, r in enumerate(rows(pdir), 1):
        print(f"{k}. [{r['step'] or '-'}] {r['what']}" + (f" ({r['why']})" if r['why'] else ''))


if __name__ == '__main__':
    main()
