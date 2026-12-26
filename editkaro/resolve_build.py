"""EditKaro: build the edit in DaVinci Resolve with one click.

The Python version of editkaro/resolve_build.lua (the one the Scripts menu runs since 0.10.2), for running from a
terminal with Resolve Studio: `python editkaro/resolve_build.py [output/<project>/resolve/edit.json]`. The same steps:
a project named after the video (0.11.0), your clips on V1/A1 with their zooms (punch-ins) set in the Inspector,
B-roll on V2 (side pictures in their box), text pop-ups on V3, the logo on V4, the music bed on A2, sound effects on
A3, every marker with its colour, note and length, the timelines "v0 EditKaro - don't touch" and "v1 my edit", and
the Deliver page's folder, name and format. Nothing in any project is deleted.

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


def pick_project(pm, plan):
    """0.11.0: the project named after the video: made the first time, opened again later; the open one if neither."""
    cur = pm.GetCurrentProject()
    want = plan.get('project')

    def same(name):                                         # EK-020: Windows: "Lanka" and "lanka" are one project
        return str(name or '').lower() == str(want).lower()
    if not want or (cur and same(cur.GetName())):
        return cur
    try:
        pm.SaveProject()                                    # the project you had open keeps your work
    except Exception:
        pass
    for name in call(pm, 'GetProjectListInCurrentFolder') or []:
        p = pm.LoadProject(name) if same(name) else None
        if p:
            say('opened your project "%s" (the new timelines go next to the old ones)' % name)
            return p
    p = pm.CreateProject(want)
    if p:
        say('made the project "%s"' % want)
        return p
    p = pm.LoadProject(want)
    if p:
        say('opened the project "%s" (made by an earlier click; the new timelines go next to the old ones)' % want)
        return p
    for n in range(2, 10):
        if cur and cur.GetName() == '%s %d' % (want, n):
            return cur                                      # (made by an earlier run for the same reason)
        p = pm.CreateProject('%s %d' % (want, n))
        if p:
            say('made the project "%s %d"' % (want, n))
            return p
    say('could not make or open the project "%s": building in the open project' % want)
    return cur


def call(obj, name, *args):
    """obj.name(*args), or None where this Resolve has no such call (1.1.1: SetEnd, GetLinkedItems are new in 21)."""
    try:
        return getattr(obj, name)(*args)
    except Exception:
        return None


def norm(s):
    return ''.join(ch for ch in str(s or '').lower() if ch.isalnum())


def pathkey(p):
    """0.14.0: a file's key: a Windows path (C:\\... or \\\\server\\...) the same with either slash and in any case, as
    Windows treats it; others as they are."""
    p = str(p or '')
    if (len(p) > 2 and p[0].isalpha() and p[1] == ':' and p[2] in '\\/') or p.startswith('\\\\'):
        return p.replace('\\', '/').lower()
    return p


def clips_by_path(folder):
    """The clips already in a media pool folder, by their file: a second build imports nothing twice."""
    out = {}
    try:
        for c in folder.GetClipList() or []:
            p = c.GetClipProperty('File Path')
            if isinstance(p, str) and p:
                out[pathkey(p)] = c
    except Exception:
        pass
    return out


def folder_named(root, name):
    try:
        for f in root.GetSubFolderList() or []:
            if f.GetName() == name:
                return f
    except Exception:
        pass
    return None


def set_deliver(project, d):
    """0.11.0: the Deliver page saves where EditKaro looks for your export, in the best format this Resolve makes."""
    if not d:
        return False
    have, lines = {}, []
    for desc, ext in sorted((project.GetRenderFormats() or {}).items()):
        codecs = project.GetRenderCodecs(ext) or {}
        for cdesc, cname in sorted(codecs.items()):
            have.setdefault(ext, []).append((norm(cdesc) + '|' + norm(cname), cname, cdesc))
        lines.append('%s (%s): %s' % (desc, ext, ', '.join(sorted(codecs))))
    for ln in lines:
        say('this Resolve can save: ' + ln)
    for want in d.get('prefer') or []:
        for key, cname, cdesc in have.get(want['ext'], []):
            if any(n in key for n in want['codec']) and project.SetCurrentRenderFormatAndCodec(want['ext'], cname):
                project.SetRenderSettings({'SelectAllFrames': True, 'TargetDir': d['dir'], 'CustomName': d['name']})
                if (d.get('kbps') or 0) > 0 and not want.get('then_mp4'):      # 2.1.0: the MP4's quality
                    call(project, 'SetRenderSettings', {'VideoQuality': int(d['kbps'])})
                    got = call(project, 'GetRenderSettings') or {}         # (EK-020: version 21 has no way to read it back)
                    if got.get('VideoQuality') == int(d['kbps']):
                        say('Deliver page quality: %s Kb/s' % d['kbps'])
                    else:
                        say('! check the quality yourself on the Deliver page: Video > Rate Control: a variable or constant '
                            'bitrate, Bitrate: %s Kb/s; "Estimated File Size": %s' % (d['kbps'], d.get('mp4_size') or '?'))
                say('Deliver page set: %s (%s, %s), saved as %s in %s' % (want['label'], cdesc, want.get('size', ''),
                                                                          d['name'], d['dir']))
                if want.get('then_mp4'):
                    say('(this Resolve makes no MP4: after your export,  python run.py final  turns it into the MP4 '
                        'you upload)')
                    if d.get('warning'):
                        say('! ' + d['warning'])
                return True
    project.SetRenderSettings({'TargetDir': d['dir'], 'CustomName': d['name']})
    say('Deliver page: the folder is set (%s); pick the format yourself' % d['dir'])
    return False


def build(resolve, plan):
    pm = resolve.GetProjectManager()
    project = pick_project(pm, plan)
    if not project:
        say('open a project first (File > New Project), then run this again')
        return False
    resolve.OpenPage('edit')
    project.SetSetting('timelineFrameRate', str(plan['fps_resolve']))       # only works before the first timeline
    project.SetSetting('timelineResolutionWidth', str(plan['width']))
    project.SetSetting('timelineResolutionHeight', str(plan['height']))
    pool = project.GetMediaPool()
    root = pool.GetRootFolder()
    folder = folder_named(root, plan['name'][:60]) or pool.AddSubFolder(root, plan['name'][:60]) or root
    pool.SetCurrentFolder(folder)
    paths = sorted({c['path'] for c in plan['clips']})
    runs = {c['path']: c['sequence'] for c in plan['clips'] if c.get('sequence')}
    items, known = {}, clips_by_path(folder)
    for p in paths:
        if pathkey(p) in known:
            items[p] = known[pathkey(p)]
            continue
        got = []
        if p in runs:                                   # 1.1.3: an effect: its numbered see-through pictures, one clip
            s = runs[p]
            got = pool.ImportMedia([{'FilePath': s['path'], 'StartIndex': s['first'], 'EndIndex': s['last']}]) or []
        got = got or pool.ImportMedia([p]) or []
        if got:
            items[p] = got[0]
        else:
            say('could not import ' + p)
    base = (plan.get('timelines') or {}).get('base') or plan['name']
    timeline, name, nth = None, base, 1
    for n in range(1, 30):                                  # built before: "<name> (2)", "<name> (3)" ...
        name = base if n == 1 else '%s (%d)' % (base, n)
        timeline = pool.CreateEmptyTimeline(name, '00:00:00:00') or pool.CreateEmptyTimeline(name)
        nth = n
        if timeline:
            break
    if not timeline:
        say('could not make a timeline called "%s"' % base)
        return False
    project.SetCurrentTimeline(timeline)
    for kind, need in (('video', plan['video_tracks']), ('audio', plan['audio_tracks'])):
        while timeline.GetTrackCount(kind) < need:
            timeline.AddTrack(kind, 'stereo') if kind == 'audio' else timeline.AddTrack(kind)
    for kind, names in (('video', plan.get('video_names') or []), ('audio', plan.get('audio_names') or [])):
        for k, n in enumerate(names, 1):
            timeline.SetTrackName(kind, k, n)
    def with_linked(got):
        """1.1.1: Resolve 21 gives back only the picture of a clip placed with its sound (the sound is linked to it)."""
        out, seen = [], set()
        for it in list(got) + [m for it in got for m in (call(it, 'GetLinkedItems') or [])]:
            key = call(it, 'GetUniqueId') or id(it)
            if key not in seen:
                seen.add(key)
                out.append(it)
        return out

    def trim(it, c):
        """1.1.1: a clip Resolve placed longer or shorter than planned (a picture gets Resolve's still length, 5 s; a
        clip one frame short where the end frame isn't counted) is trimmed where it is, its sound with it (21.2.1+)."""
        return bool(call(it, 'SetEnd', c['record'] + c['frames'])) and call(it, 'GetDuration') == c['frames']

    end_fix, failed, zoomed, links, long = None, [], 0, {}, []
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
        if end_fix is None and c.get('media_type') != 2 and not c.get('still'):   # is the end frame counted? the first clip
            dur = got[0].GetDuration()
            end_fix = c['frames'] - dur if dur else 0
            if end_fix and not trim(got[0], c):         # an older Resolve: out with its sound, and in again
                timeline.DeleteClips(with_linked(got))
                info['endFrame'] = c['end'] + end_fix
                again = pool.AppendToTimeline([info]) or []
                if not again:                           # its place still taken: as it was (a frame short at most)
                    info['endFrame'] = c['end']
                    again = pool.AppendToTimeline([info]) or []
                if not again:
                    failed.append(c['name'])
                got = again
        elif got[0].GetDuration() != c['frames'] and not trim(got[0], c) and c.get('still'):
            long.append(c['name'])                      # an older Resolve: the picture stays 5 s long
        got = with_linked(got)
        for it in got:                                  # picture and sound come back; the zoom sticks to the picture
            if c.get('transform') and it.SetProperties(c['transform']):
                zoomed += 1
            if c.get('crop'):                           # EK-029: two people side by side: each picture's sides cut off
                call(it, 'SetProperties', c['crop'])
            if c.get('off'):                            # EK-029: the camera not chosen: on its track, switched off
                call(it, 'SetClipEnabled', False)
            if c.get('color'):
                it.SetClipColor(c['color'])
            if c.get('volume'):                         # 1.1.0: a take evened out with the next (the sound's volume)
                try:
                    it.SetProperties({'AudioVolume': c['volume']})
                except Exception:                       # (an older Resolve: no volume from a script)
                    pass
            if c.get('link'):                           # 0.14.0: the picture and its cleaned voice, linked below
                links.setdefault(c['link'], []).append(it)
    # 0.14.0: a picture and its cleaned voice (Resolve reads your original files, whose own sound is the noisy one) are
    # linked, so they move and trim together like a clip with its own sound
    groups = [g for g in links.values() if len(g) > 1]
    linked = 0
    for g in groups:
        try:
            linked += 1 if timeline.SetClipsLinked(g, True) else 0
        except Exception:
            pass
    if groups:
        say('the voice track plays the cleaned voice: %d of %d clips linked to their picture%s'
            % (linked, len(groups), ' (select a picture and its voice, right-click > Link Clips)' if linked < len(groups)
               else ''))
    for n in plan.get('audio_off') or []:                   # EK-029: the second recording's own sound: there, not heard
        call(timeline, 'SetTrackEnable', 'audio', n, False)
    if long:
        say("%d picture(s) kept Resolve's own length (this Resolve can't trim from a script): shorten them to their "
            "marker by hand: %s" % (len(long), ', '.join(long[:12])))
    for m in plan['markers']:
        timeline.AddMarker(m['frame'], COLORS.get(m['color'], 'Red'), m['name'], m['note'], max(1, m['duration']))
    say('built "%s": %d clips, %d zooms and boxes set, %d markers' % (name, len(plan['clips']) - len(failed), zoomed,
                                                                      len(plan['markers'])))
    if failed:
        say('not placed (%d): %s' % (len(failed), ', '.join(failed[:12])))
    for n in plan.get('by_hand') or []:
        say('by hand: ' + n)
    work, opened = (plan.get('timelines') or {}).get('work'), timeline
    if work:                                                # 0.11.0: you edit a copy; EditKaro's edit stays as it was
        wname = work if nth == 1 else '%s (%d)' % (work, nth)
        try:
            copy = timeline.DuplicateTimeline(wname)
        except Exception:
            copy = None
        if copy:
            project.SetCurrentTimeline(copy)
            opened = copy
            say('your working copy: "%s" (open now). "%s" stays as EditKaro made it; before a big change, right-click '
                'your timeline in the media pool > Duplicate Timeline' % (wname, name))
        else:
            say('make your working copy yourself: right-click "%s" in the media pool > Duplicate Timeline' % name)
    for m in plan.get('more') or []:                        # EK-027: the full version of a video made shorter, next to it
        try:
            build(resolve, m)
        except Exception as e:
            say('the timeline "%s" could not be built (%s)' % ((m.get('timelines') or {}).get('base'), e))
        project.SetCurrentTimeline(opened)                  # your edit stays the one that is open
    try:
        set_deliver(project, plan.get('deliver'))
    except Exception as e:
        say('Deliver page not set (%s): pick the folder and format yourself' % e)
    try:
        pm.SaveProject()
    except Exception:
        pass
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
