"""Sound effects by mood (1.0.0): which sounds folder EditKaro uses, and the free starter set. (The starter set, its
download and its log are copied from ClipKaro's clipper/sfx.py, versions 2.7 and 3.1; same owner, MIT.)

    python run.py sounds              which folder is used, and how many sounds each mood has
    python run.py sounds starter      download the free starter set (install.py does it), only what is missing

The folder: settings "sounds_folder", else EditKaro's own sounds/, else ClipKaro's next to EditKaro (one set of
sounds for both tools), else the simple built-in sounds made by code (synth.py). The starter set goes into EditKaro's
sounds/ only when none of your folders has sounds yet: 33 short sounds from Mixkit (Sound Effects Free License: free
for personal and commercial videos, no credit needed), the same ClipKaro uses. Mixkit's terms allow using them in
videos but not sharing the files, so they come straight from Mixkit at setup and are never on GitHub.
sounds/.starter.json writes down which came: a failed download comes on the next setup, a deleted one stays deleted,
and a folder with only your own sounds is left alone.
"""
import argparse
import urllib.request

from .common import ROOT, load_json, save_json, settings

MINE = ROOT / 'sounds'
EXTS = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.opus')
STARTER = {
    'shock': [(2299, 'short-bass-hit'), (2303, 'futuristic-bass-hit'), (2300, 'knocking-sub-bass'),
              (549, 'deep-cinematic-drum-impact'), (2908, 'movie-trailer-epic-impact')],
    'funny': [(2894, 'boing-hit'), (2895, 'metallic-boing'), (702, 'vinyl-record-scratch'), (579, 'drum-joke-accent'),
              (2893, 'bad-joke-drums'), (2886, 'clown-horn'), (2813, 'squeaky-toy-hits'), (746, 'cartoon-dazzle-birds')],
    'fail': [(948, 'wrong-answer-bass-buzzer'), (950, 'game-show-wrong-buzz'), (744, 'trombone-disappoint'),
             (473, 'cartoon-failure-piano')],
    'reveal': [(961, 'musical-reveal'), (722, 'horns-fanfare-tada'), (871, 'fairy-magic-sparkle'), (960, 'tile-game-reveal')],
    'attention': [(586, 'attention-bell-ding'), (931, 'service-bell-ding'), (2354, 'message-pop-alert')],
    'hype': [(459, 'male-crowd-cheering'), (531, 'party-crowd-cheer')],
    'money': [(1993, 'clinking-coins'), (1989, 'money-bag-drop'), (1992, 'coin-win')],
    'sad': [(472, 'slow-sad-trombone'), (529, 'sad-party-horn')],
    'fear': [(773, 'horror-impact'), (677, 'cinematic-glass-hit-suspense')],
}
STARTER_URL = 'https://assets.mixkit.co/active_storage/sfx/{id}/{id}-preview.mp3'
STARTER_NOTE = '''Sound effects from Mixkit (https://mixkit.co/free-sound-effects/), under the Mixkit Sound Effects Free
License: free for personal and commercial videos, no credit needed. EditKaro's starter set (the same as ClipKaro's);
each file name ends with its Mixkit id and came from https://assets.mixkit.co/active_storage/sfx/<id>/<id>-preview.mp3
Delete any you don't like, or add your own next to them.
'''


def has_sounds(d):
    return d.is_dir() and any(p.suffix.lower() in EXTS for p in d.rglob('*'))


def chosen():
    """(the sounds folder polish uses, why) - the same rule as polish.folder('sounds')."""
    from .polish import folder
    s = settings().get('sounds_folder')
    d = folder('sounds')
    if s:
        return d, 'settings "sounds_folder"'
    if d == MINE:
        return d, "EditKaro's own"
    if d.parent.parent == ROOT.parent:
        return d, f"{d.parent.name}'s, shared with it"
    return d, 'the simple built-in ones (made by code)'


def starter(quiet=False):
    """Download the starter set into EditKaro's sounds/ when it is the folder to fill: all of it into a mood folder
    with no sounds yet, and into a folder holding part of the set the sounds whose download failed before. Not when
    another folder already gives the sounds (settings, or ClipKaro's next to EditKaro). Ends on one [ok] / [!] line.
    Returns the number added."""
    d, why = chosen()
    if d != MINE and 'built-in' not in why:
        if not quiet:
            print(f'[ok] sound effects: {why} ({d})')
        return 0
    log = MINE / '.starter.json'
    written = load_json(log)
    came = {m: set(written.get(m, [])) if written else set() for m in STARTER}
    added, failed = 0, 0
    for mood, items in STARTER.items():
        folder = MINE / mood
        folder.mkdir(parents=True, exist_ok=True)
        have = {p.name for p in folder.iterdir() if p.suffix.lower() in EXTS}
        came[mood] |= {sid for sid, name in items if f'mixkit-{name}-{sid}.mp3' in have}
        if not have:
            todo = items                               # an empty folder gets the whole set
        elif not came[mood] or written is None:
            continue                                   # only your own sounds (or set up before the log): left alone
        else:                                          # part of the set: only what never came (a failed download)
            todo = [(sid, name) for sid, name in items if sid not in came[mood]]
        for sid, name in todo:
            dest = folder / f'mixkit-{name}-{sid}.mp3'
            try:
                req = urllib.request.Request(STARTER_URL.format(id=sid), headers={'User-Agent': 'Mozilla/5.0 (EditKaro)'})
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = r.read()
                if len(data) < 2000:
                    raise ValueError('too small')
                dest.write_bytes(data)
                came[mood].add(sid)
                added += 1
            except Exception as e:
                failed += 1
                if not quiet:
                    print(f'   ! {mood}/{dest.name}: {type(e).__name__}')
    save_json(log, {m: sorted(v) for m, v in came.items() if v})
    if added:
        (MINE / 'SOURCES.txt').write_text(STARTER_NOTE + ''.join(
            f"{m + '/':<11} " + ', '.join(f'{n} {i}' for i, n in v) + '\n' for m, v in STARTER.items()), encoding='utf-8')
    if not quiet:
        if failed:
            print(f'[!] sound effects: {failed} of {added + failed} starter sounds could not be downloaded (no internet, '
                  'or Mixkit did not answer). Run `python install.py` again later, or `python run.py sounds starter`: '
                  'it fetches only the missing ones. Edits work without them (simple built-in sounds fill in).')
        else:
            print(f'[ok] sound effects: {added} free starter sound{"s" if added != 1 else ""} downloaded into {MINE}'
                  if added else f'[ok] sound effects: {why} ({d}), nothing new to download')
    return added


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', nargs='?', choices=['starter'], help='starter: download the free starter set')
    a = ap.parse_args()
    if a.what == 'starter':
        starter()
        return
    d, why = chosen()
    print(f'sounds: {why} ({d})')
    moods = sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []
    for m in moods:
        n = sum(1 for p in m.iterdir() if p.suffix.lower() in EXTS)
        print(f'   {m.name:<10} {n} sound{"s" if n != 1 else ""}')
    from .polish import GAIN
    missing = [m for m in GAIN if not any(x.name.lower() == m for x in moods)]
    if missing and settings().get('builtin_sounds', True):
        print(f'   (no folder for {", ".join(missing)}: the simple built-in sounds fill in)')


if __name__ == '__main__':
    main()
