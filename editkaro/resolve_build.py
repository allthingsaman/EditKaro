"""EditKaro: build the edit in DaVinci Resolve with one click.

`python run.py export <project>` copies this script into Resolve's Scripts folder (Edit) and writes the project's
resolve/edit.json. In Resolve: open (or make) a project, go to the Edit page, then Workspace > Scripts > EditKaro.
It builds a new timeline from your latest export: your clips on V1/A1 with their zooms (punch-ins) set in the
Inspector, B-roll on V2 (side pictures in their box), text pop-ups on V3, the logo on V4, the music bed on A2,
sound effects on A3, and every marker with its colour, note and length. Nothing in your project is deleted.

It runs inside Resolve (free or Studio), where `resolve` is already defined. Plain Python 3.6, no other files.
"""
import json
import os
import sys

POINTER = os.path.join(os.path.expanduser('~'), '.cache', 'editkaro', 'resolve-latest.json')
COLORS = {'red': 'Red', 'yellow': 'Yellow', 'blue': 'Blue', 'purple': 'Purple', 'green': 'Green', 'cyan': 'Cyan'}


def say(msg):
    print('[EditKaro] ' + msg)
    sys.stdout.flush()


def get_resolve():
    g = globals()
    if g.get('resolve'):
        return g['resolve']
    if g.get('bmd'):
        return g['bmd'].scriptapp('Resolve')
    try:
        import DaVinciResolveScript as dvr                     # outside Resolve (Studio only)
        return dvr.scriptapp('Resolve')
    except ImportError:
        return None


def load_plan(path=None):
    if not path:
        with open(POINTER, encoding='utf-8') as f:
            path = json.load(f)['edit']
    with open(path, encoding='utf-8') as f:
        return json.load(f), path


def build(resolve, plan):
    pm = resolve.GetProjectManager()
    project = pm.GetCurrentProject()
    if not project:
        say('open a project first (File > New Project), then run this again')
        return False
    resolve.OpenPage('edit')
    project.SetSetting('timelineFrameRate', str(plan['fps_resolve']))       # only works before the first timeline
    project.SetSetting('timelineResolutionWidth', str(plan['width']))
    project.SetSetting('timelineResolutionHeight', str(plan['height']))
    pool = project.GetMediaPool()
    root = pool.GetRootFolder()
    folder = pool.AddSubFolder(root, plan['name'][:60]) or root
    pool.SetCurrentFolder(folder)
    paths = sorted({c['path'] for c in plan['clips']})
    items = {}
    for p in paths:
        got = pool.ImportMedia([p]) or []
        if got:
            items[p] = got[0]
        else:
            say('could not import ' + p)
    timeline, name = None, plan['name']
    for n in range(1, 30):                                  # built before: "<name> 2", "<name> 3" ...
        name = plan['name'] if n == 1 else '%s %d' % (plan['name'], n)
        timeline = pool.CreateEmptyTimeline(name, '00:00:00:00') or pool.CreateEmptyTimeline(name)
        if timeline:
            break
    if not timeline:
        say('could not make a timeline called "%s"' % plan['name'])
        return False
    project.SetCurrentTimeline(timeline)
    for kind, need in (('video', plan['video_tracks']), ('audio', plan['audio_tracks'])):
        while timeline.GetTrackCount(kind) < need:
            timeline.AddTrack(kind, 'stereo') if kind == 'audio' else timeline.AddTrack(kind)
    for kind, names in (('video', plan.get('video_names') or []), ('audio', plan.get('audio_names') or [])):
        for k, n in enumerate(names, 1):
            timeline.SetTrackName(kind, k, n)
    end_fix, failed, zoomed = None, [], 0
    for c in sorted(plan['clips'], key=lambda c: (c['track_kind'] != 'video', c['track'], c['record'])):
        mpi = items.get(c['path'])
        if not mpi:
            failed.append(c['name'])
            continue
        info = {'mediaPoolItem': mpi, 'startFrame': c['start'], 'endFrame': c['end'] + (end_fix or 0),
                'trackIndex': c['track'], 'recordFrame': c['record']}
        if c.get('media_type'):
            info['mediaType'] = c['media_type']
        got = pool.AppendToTimeline([info]) or []
        if not got:
            failed.append(c['name'])
            continue
        if end_fix is None and c.get('media_type') != 2:   # is the end frame counted? measured on the first clip
            dur = got[0].GetDuration()
            end_fix = c['frames'] - dur if dur else 0
            if end_fix:
                timeline.DeleteClips(got)
                info['endFrame'] = c['end'] + end_fix
                got = pool.AppendToTimeline([info]) or []
        for it in got:                                  # picture and sound come back; the zoom sticks to the picture
            if c.get('transform') and it.SetProperties(c['transform']):
                zoomed += 1
            if c.get('color'):
                it.SetClipColor(c['color'])
    for m in plan['markers']:
        timeline.AddMarker(m['frame'], COLORS.get(m['color'], 'Red'), m['name'], m['note'], max(1, m['duration']))
    say('built "%s": %d clips, %d zooms and boxes set, %d markers' % (name, len(plan['clips']) - len(failed), zoomed,
                                                                      len(plan['markers'])))
    if failed:
        say('not placed (%d): %s' % (len(failed), ', '.join(failed[:12])))
    for n in plan.get('by_hand') or []:
        say('by hand: ' + n)
    return True


def main(path=None):
    resolve = get_resolve()
    if not resolve:
        say('run this from inside DaVinci Resolve: Workspace > Scripts > EditKaro')
        return False
    try:
        plan, where = load_plan(path)
    except (OSError, ValueError, KeyError) as e:
        say('no EditKaro export found (%s): run  python run.py export <project>  first' % e)
        return False
    say('building from ' + where)
    return build(resolve, plan)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
