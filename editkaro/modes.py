"""EK-048: one word says how much work goes into a video: basic, standard or advanced.

    python run.py mode                            the three modes, switch by switch, and which one your next video gets
    python run.py mode <project>                  this video: its mode, every switch, and who decided it
    python run.py mode <project> basic            his word for this video ("quick", "save my limit" = basic; "deep", "best quality" =
                                                  advanced; "off" = every switch as the settings say, as before EK-048)

TABLE is the one place that says what a mode switches, and `value` the one door to it. Who wins, the strongest first:
  1. a wish for this video            output/<project>/project.json, the switch itself ("critic": true)
  2. what you set for all your videos  settings.local.json (private)
  3. the mode                         project.json "mode", written when the project begins (settings "mode"), or his word later
  4. the default                      settings.json, then common.DEFAULT_SETTINGS
A project without a mode (everything begun before 30 Dec 2026) counts as "off": each switch exactly as before.

`settings()` itself knows no mode. So whatever is not in TABLE can't change with one: the cut, the sound, the loudness, `qa`, the
captions, private things, autopilot's list of checks and the score to reach (`min_score`) are the same in all three
(tests/test_modes.py holds that).
"""
import argparse
import re
from datetime import datetime
from pathlib import Path

from .common import DEFAULT_SETTINGS, ROOT, die, load_json, project_dir, set_by_you, settings, update_project

NAMES = ('basic', 'standard', 'advanced')
# what he may call them (the same words as in ClipKaro)
WORDS = {'basic': 'basic', 'quick': 'basic', 'save my limit': 'basic', 'save limit': 'basic', 'low usage': 'basic',
         'standard': 'standard', 'normal': 'standard',
         'advanced': 'advanced', 'deep': 'advanced', 'best quality': 'advanced', 'best': 'advanced',
         'off': 'off', 'none': 'off', 'false': 'off'}

# the switches                      basic      standard   advanced (= today's defaults: tests/test_modes.py)
TABLE = {
    'broll_only':                  ('named',   'all',     'all'),       # clips only for what he names
    'research':                    ('library', 'library', 'deep'),      # helpers that look up the best footage of each person
    'proof_cards':                 (False,     True,      True),        # the page that proves a fact he states
    'critic':                      (False,     True,      True),        # a fresh critic looks at the finished edit
    'max_fix_rounds':              (1,         1,         3),           # ... and so many rounds of repairs
    'viewer_looks':                (0,         1,         2),           # a gaming video: so often a stranger watches it
    'strangers':                   (1,         1,         3),           # ... and so many of them each time (EK-053)
    'joke_versions':               (1,         1,         3),           # ... so many ideas for each written joke
    'fun_from_picture':            (False,     True,      True),        # ... somebody who hears nothing looks for the fun in the picture (EK-052)
    'film_shelves':                (False,     'new',     'new'),       # ... film lines from the shelves, chosen by two who see the scene (EK-054)
    'joke_designs':                (False,     True,      True),        # ... jokes drawn as real things
    'gaming_music_looks':          (False,     True,      True),        # ... music at a moment, looks over the picture
}
GAMING = ('viewer_looks', 'strangers', 'joke_versions', 'fun_from_picture', 'film_shelves', 'joke_designs', 'gaming_music_looks')
TALKING = ('broll_only', 'research', 'proof_cards')
FROM = {'video': 'your wish for this video', 'yours': 'your settings.local.json', 'mode': 'the mode', 'default': 'the default'}


def clean(word):
    """His word -> basic | standard | advanced | off; None when it is no mode. (Nothing at all is "off".)"""
    if word is None or word is False:
        return 'off'
    w = re.sub(r'\s+', ' ', str(word).strip().strip('"\'').lower())
    return WORDS.get(re.sub(r' ?mode$', '', w)) or ('off' if not w else None)


def _project(pdir):
    return (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir is not None else {}


def of(pdir=None, project=None):
    """The mode of this video: its project.json says it (one for each kind of video: the kind decides). -> basic | standard | advanced |
    off (a project that began before the modes, or a word nobody knows)."""
    p = project if project is not None else _project(pdir)
    want = p.get('mode')
    if isinstance(want, dict):                          # {"default": "advanced", "gaming": "standard"}
        want = want.get(p.get('genre') or 'default', want.get('default', DEFAULT_SETTINGS['mode']))
    return clean(want) or 'off'


def first(cfg=None):
    """What a new project writes down: the setting "mode" as it is now, a word or one for each kind of video (the kind is often known
    only later)."""
    want = (settings() if cfg is None else cfg).get('mode', DEFAULT_SETTINGS['mode'])
    if isinstance(want, dict):
        for kind, word in want.items():
            if clean(word) is None:
                print(f'   ! settings "mode", "{kind}": "{word}" is no mode ({", ".join(NAMES)}, off): every switch as the settings say')
        return {str(k): clean(w) or 'off' for k, w in want.items()}
    if clean(want) is None:
        print(f'   ! settings "mode": "{want}" is no mode ({", ".join(NAMES)}, off): every switch as the settings say')
    return clean(want) or 'off'


def value(pdir, key, cfg=None, project=None):
    """The value of a switch for this video (the order at the top). cfg: the settings, when the caller has them already."""
    return decided(pdir, key, cfg, project)[0]


def decided(pdir, key, cfg=None, project=None):
    """-> (the value, who decided it: 'video' | 'yours' | 'mode' | 'default')."""
    p = project if project is not None else _project(pdir)
    if p.get(key) is not None:
        return p[key], 'video'
    cfg = settings() if cfg is None else cfg
    usual = cfg.get(key, DEFAULT_SETTINGS.get(key))
    if set_by_you(key, shared=False):
        return usual, 'yours'
    name = of(project=p)
    if key in TABLE and name in NAMES:
        return TABLE[key][NAMES.index(name)], 'mode'
    return usual, 'default'


def every(pdir=None, project=None, cfg=None):
    """[(switch, value, who decided it)] for one video, in the table's order."""
    p = project if project is not None else _project(pdir)
    cfg = settings() if cfg is None else cfg
    return [(k, *decided(pdir, k, cfg, p)) for k in TABLE]


# ---------------------------------------------------------------- in plain words

def _without(key, v):
    """What this value leaves out, against the most EditKaro does ('' = nothing)."""
    if key == 'broll_only' and v == 'named':
        return 'clips where you name nobody (the films, games and people you name get theirs)'
    if key == 'research' and v != 'deep':
        return 'the helpers that look up the best footage of each person and scene'
    if key == 'proof_cards' and not v:
        return 'proof cards for the facts you state'
    if key == 'critic' and not v:
        return "the critic's look at the finished edit (the automatic checks stay)"
    if key == 'max_fix_rounds' and int(v) < 3:
        return 'more than one round of repairs' if int(v) == 1 else f'more than {int(v)} rounds of repairs'
    if key == 'viewer_looks' and int(v) < 2:
        return 'a stranger who watches it' if int(v) < 1 else 'a second look by strangers'
    if key == 'strangers' and int(v) < 3:
        return 'three different strangers instead of one' if int(v) < 2 else 'a third stranger'
    if key == 'joke_versions' and int(v) < 3:
        return 'three ideas for each joke' if int(v) <= 1 else ''
    if key == 'fun_from_picture' and not v:
        return 'the helper who looks for jokes in the picture'
    if key == 'film_shelves' and not v:
        return 'the two helpers who choose a film line for each scene'
    if key == 'joke_designs' and not v:
        return 'jokes drawn as real things (they come as plain letters)'
    if key == 'gaming_music_looks' and not v:
        return 'music and effects over the picture'
    return ''


def why(pdir, key, project=None):
    """Who decided this switch, for a line that says something is off: 'basic mode' | 'settings "critic": false' | ..."""
    p = project if project is not None else _project(pdir)
    v, who = decided(pdir, key, None, p)
    said = {True: 'true', False: 'false'}[v] if isinstance(v, bool) else v if isinstance(v, (int, float)) else f'"{v}"'
    return f'{of(project=p)} mode' if who == 'mode' else f'project.json "{key}": {said}' if who == 'video' else f'settings "{key}": {said}'


def left_out(pdir=None, project=None, cfg=None):
    """What this video goes without, in plain words: only what fits its kind (a game has no proof cards, a review no viewer)."""
    p = project if project is not None else _project(pdir)
    rows = {k: v for k, v, _ in every(pdir, p, cfg)}
    other = TALKING if p.get('genre') == 'gaming' else GAMING
    out = []
    for k, v in rows.items():
        if k in other or k == 'max_fix_rounds' and not rows['critic'] or k == 'strangers' and not rows['viewer_looks']:
            continue
        try:
            text = _without(k, v)
        except (TypeError, ValueError):                 # (a strange value of his: no reason to stop)
            text = ''
        if text:
            out.append(text)
    return out


def line(pdir=None, project=None, cfg=None):
    """The one line of the first message: the mode, what it leaves out, and the word that brings it back. '' for a video without one."""
    p = project if project is not None else _project(pdir)
    name = of(project=p)
    if name == 'off':
        return ''
    less = left_out(pdir, p, cfg)
    more = {'basic': 'say "standard mode" or "advanced mode" for more', 'standard': 'say "advanced mode" for all of it, "basic mode" to save your limit',
            'advanced': 'say "standard mode" or "basic mode" to save your limit'}[name]
    return f"Mode: {name}. " + (f"Left out: {'; '.join(less)}" if less else 'Nothing is left out') + f' ({more}).'


def history_line(pdir):
    """For `timing`: which way this video was made: "mode: basic (advanced until 30 Dec 14:20)"."""
    p = _project(pdir)
    was = ', '.join(f"{w['mode']} until {datetime.fromisoformat(w['until']):%d %b %H:%M}" for w in p.get('mode_was') or [])
    name = of(project=p)
    return f"mode: {name if name != 'off' else 'none, every switch as the settings say'}" + (f' ({was})' if was else '')


def shown(v):
    return {True: 'yes', False: 'no'}.get(v, str(v)) if isinstance(v, bool) else str(v)


def table():
    """The three modes, switch by switch."""
    rows = [('switch', *NAMES)] + [(k, *(shown(v) for v in vs)) for k, vs in TABLE.items()]
    return [f'   {a:<20} {b:<10} {c:<10} {d}' for a, b, c, d in rows]


def told(pdir):
    """This video, as lines: the mode, the first message's line, every switch and who decided it."""
    p, cfg = _project(pdir), settings()
    name, was = of(project=p), p.get('mode_was') or []
    out = [f"-> {Path(pdir).name}: " + (f'{name} mode' if name != 'off' else 'no mode: every switch as the settings say, as before')
           + (f" ({', '.join(w['mode'] for w in was)} before)" if was else '')]
    if text := line(pdir, p, cfg):
        out.append(f'   {text}')
    shared = load_json(ROOT / 'settings.json', {}) or {}
    for k, v, who in every(pdir, p, cfg):
        note = f'   (settings.json says {shown(shared[k])}: to have it in every mode, put it into settings.local.json)' \
            if who == 'mode' and k in shared and shared[k] != v else ''
        out.append(f'   {k:<20} {shown(v):<10} {FROM[who]}{note}')
    return out


# ---------------------------------------------------------------- his word

def choose(pdir, word):
    """His word for this video, now or in the middle of it: only the steps still to come follow it, what is done stays. -> the mode."""
    name = clean(word) or die(f'"{word}" is no mode: ' + ', '.join(NAMES) + ' (or off: every switch as the settings say)')
    p = _project(pdir)
    before = of(project=p)
    if before != name and p.get('mode') is not None:
        was = [*(p.get('mode_was') or []), {'mode': before, 'until': datetime.now().isoformat(timespec='seconds')}]
        update_project(pdir, {'mode': name, 'mode_was': was})
    elif p.get('mode') != name:                         # (the project's first one; or one for each kind, now fixed)
        update_project(pdir, {'mode': name})
    return name


def open_steps(pdir):
    """What a mode changed in the middle leaves half done: lines with the command for it."""
    doc = load_json(Path(pdir) / 'critic' / 'fixes.json', None)
    if doc and not doc.get('final') and not value(pdir, 'critic'):
        return [f'the critic had begun: python run.py critic {Path(pdir).name} --stop   (what is repaired stays, his list goes with the storyboard)']
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('mode', nargs='*', help='basic | standard | advanced | off, or his own word for it')
    a = ap.parse_args()
    if not a.project:
        now = first()
        print('\n'.join(table()))
        print('\nyour next video: ' + (now if isinstance(now, str) else ', '.join(f'{k}: {v}' for k, v in now.items()))
              + '   (settings "mode"; your own: settings.local.json; one video: "basic mode" in the message)')
        return
    pdir = project_dir(a.project)
    if a.mode:
        begun = (pdir / 'timeline.json').exists()
        choose(pdir, ' '.join(a.mode))
        if begun:
            print('-> what is done stays; the steps still to come follow it')
        for ln in open_steps(pdir):
            print(f'   ! {ln}')
    print('\n'.join(told(pdir)))


if __name__ == '__main__':
    main()
