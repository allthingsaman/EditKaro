"""EK-022: where you are seen. Which frames of your recordings the finished video really shows, so that only those go through
the background blur's model (bgblur.py): not what a full-screen clip hides, not the scenes you name, not a shot without you.

Everything here is lists of frames, no pictures and no model. A span is [first frame, the frame after the last] in the
recording's own count; a list of spans is sorted and its spans never touch.
"""
import re
from fractions import Fraction
from pathlib import Path

from .common import load_json, rate, settings

HANDLE_S = 0.5              # seconds of room made around each used stretch
SHORT_S = 1.0               # a hidden stretch shorter than this is blurred with its neighbours (no part of its own)
SNAP_S = 0.75               # a named scene (or a shot without you) this close to a clip's edge takes the whole edge


# ---------------------------------------------------------------- spans

def join(spans, gap=0):
    """Spans sorted and merged; two closer than `gap` frames become one."""
    out = []
    for a, b in sorted([int(a), int(b)] for a, b in spans if b > a):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def without(spans, holes):
    """The spans with the holes cut out of them."""
    out, holes = [], join(holes)
    for a, b in join(spans):
        for x, y in holes:
            if y <= a or x >= b:
                continue
            if x > a:
                out.append([a, x])
            a = max(a, y)
        if a < b:
            out.append([a, b])
    return out


def common_to(spans, others):
    """What lies in both."""
    return without(spans, without([[min((a for a, _ in spans), default=0), max((b for _, b in spans), default=0)]], others))


# ---------------------------------------------------------------- what the edit shows of you

def talking_spans(timeline):
    """{recording path: [[a, b], ...]}: the stretches of your recordings the edit shows on V1 (the cold open's tail
    too), HANDLE_S around each, merged. Only recordings (never B-roll, pictures, the held frame or the outro file)."""
    fps = rate(timeline['fps'])
    from .alongside import no_camera
    from .timeline import cold_open_tails
    items = list(timeline['tracks']['V1']) + [p for t in cold_open_tails(timeline.get('cold_open')) for p in t]
    by = {}
    for it in items:
        m = timeline['media'].get(it.get('media')) or {}
        if m.get('kind') not in (None, 'raw') or not m.get('fps') or m.get('polish') or no_camera(m):
            continue
        dur = float(m.get('duration') or 1e9)
        a, b = max(0.0, float(it['src_in']) - HANDLE_S), min(dur, float(it['src_out']) + HANDLE_S)
        by.setdefault(m['path'], []).append([a, b])
    out = {}
    for path, spans in by.items():
        spans.sort()
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1] + 2 * HANDLE_S:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        fr = []
        for a, b in merged:                              # whole frames
            fa, fb = int(round(Fraction(a).limit_denominator(100000) * fps)), int(round(Fraction(b).limit_denominator(100000) * fps))
            fr.append([fa, fb])
        out[path] = fr
    return out


def visible_only(cfg=None):
    """Only where you are seen (EK-022)? settings "background_blur_visible_only": true or false; not set: yes, but with
    "background_blur": "auto" or "always" all of it, under the clips too: those two do exactly what they did before."""
    from .bgblur import mode
    cfg = settings() if cfg is None else cfg
    got = cfg.get('background_blur_visible_only')
    return mode(cfg) not in ('auto', 'always') if got is None else got is not False


def hides(it, m, W=0, H=0):
    """Does this clip on V2 hide you completely? Full screen only: not a picture in a box, a ring, a purple card (the clip
    that comes there may be shorter), a see-through picture; and with settings "broll_fit": "as_is" (a clip of another
    shape is not filled up) only one of the frame's own shape."""
    from .export import boxed
    if it.get('layout', 'full') != 'full' or boxed(it) or any(it.get(k) for k in ('ring', 'overlay', 'placeholder', 'sketch')):
        return False
    from . import fit
    if fit.mode() == 'as_is':
        w, h = m.get('width'), m.get('height')
        return bool(w and h and W and H) and not fit.needs_fit(int(w), int(h), None, W, H)
    if str(m.get('path', '')).lower().endswith(('.png', '.webp')):
        try:
            from PIL import Image
            with Image.open(m['path']) as im:
                if im.mode in ('RGBA', 'LA', 'PA') and im.getchannel('A').getextrema()[0] < 250:
                    return False
        except (OSError, ValueError):
            pass
    return True


def shown_pieces(timeline, only=True):
    """What the finished video really shows of your recordings, to the frame, without what full-screen clips hide
    (only=False: with it): [(clip of V1, its media, [[frame in, frame out], ...]), ...], the cold open's copies too."""
    from .alongside import no_camera
    from .timeline import with_cold_open
    fps = rate(timeline['fps'])
    shown = timeline if (timeline.get('cold_open') or {}).get('applied') else with_cold_open(timeline)
    W, H = int(timeline.get('width') or 0), int(timeline.get('height') or 0)
    media = shown['media']
    covers = join([it['rec_f'], it['rec_f'] + it['len_f']] for it in shown['tracks'].get('V2') or []
                  if only and hides(it, media.get(it.get('media')) or {}, W, H))
    if only and shown.get('together'):                  # EK-029: the other recording alone in the picture
        on = {tr: [[it['rec_f'], it['rec_f'] + it['len_f']] for it in shown['tracks'].get(tr) or [] if it.get('enabled') is not False
                   and (tr == 'O2' or not it.get('box'))] for tr in ('O1', 'O2')}
        covers = join([*covers, *without(on['O1'], on['O2'])])
    out = []
    for it in shown['tracks']['V1']:
        m = media.get(it.get('media')) or {}
        if m.get('kind') not in (None, 'raw') or not m.get('fps') or m.get('polish') or no_camera(m):
            continue
        fa = int(round(Fraction(it['src_in']).limit_denominator(100000) * fps))
        fb = int(round(Fraction(it['src_out']).limit_denominator(100000) * fps))
        see = [[fa, fb]]
        if covers and 'rec_f' in it:
            at = fa - int(it['rec_f'])                  # (edit frame + at = the recording's frame)
            see = without(see, [[a + at, b + at] for a, b in covers])
        out.append((it, m, see))
    return out


def seen_spans(timeline, spans_by=None, leave=None, cfg=None):
    """{path: (must, soft)}: where the blur is needed. must: the frames of you the video shows, exactly. soft: the same
    with half a second more on each side (a clip trimmed a little needs no new blur), short gaps closed. leave: {path:
    spans} never blurred (the scenes he named, the shots without him)."""
    fps = float(rate(timeline['fps']))
    spans_by = talking_spans(timeline) if spans_by is None else spans_by
    leave = leave or {}
    by = {}
    only = visible_only(cfg)
    for _, m, see in shown_pieces(timeline, only):
        by.setdefault(m['path'], []).extend(see)
    grow, short = int(round(HANDLE_S * fps)), int(round(SHORT_S * fps))
    ends = [it for it in timeline['tracks']['V1'] if (timeline['media'].get(it.get('media')) or {}).get('path') in spans_by]
    last = ends[-1] if ends else None                   # the last frame may be held at the end (polish): seen
    out = {}
    for path, spans in spans_by.items():
        off = join(leave.get(path) or [])
        must = without(by.get(path) or [], off)
        wide = [[a - grow, b + grow] for a, b in must]
        if last and timeline['media'][last['media']]['path'] == path:
            fb = int(round(float(last['src_out']) * fps))
            if not common_to([[fb - 2, fb]], off):
                wide.append([fb - grow, fb + grow])
                must = join(must + ([[fb - 2, fb]] if timeline.get('hold') else []))
        soft = []
        for a, b in spans:                              # (each stretch on its own; short gaps, its ends too, closed)
            part = [[max(a, x), min(b, y)] for x, y in without(wide, off) if x < b and y > a]
            closed = []
            for x, y in join(part, short):
                closed.append([a if x - a < short else x, b if b - y < short else y])
            soft += closed if only else [[a, b]]
        out[path] = (without(must, off), without(soft, off))
    return out


LINES_RE = re.compile(r'^\s*[Ll](\d+)\s*(?:-\s*[Ll]?(\d+))?\s*$')
PART_RE = re.compile(r'^\s*part\s+(\d+)\s+(.*)$', re.I)


def named_scenes(pdir, timeline, wishes=None):
    """The scenes that stay sharp because he said so (project.json "blur_keep_sharp": "L12", "L12-L18", "2:10-2:25" in the
    recording, "part 2 0:30-0:50" in that file): ({path: spans}, [what could not be found]). An edge close to a clip's edge
    takes all of it: the picture never turns sharp a moment after a cut."""
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    wishes = project.get('blur_keep_sharp') if wishes is None else wishes
    wishes = [wishes] if isinstance(wishes, str) else list(wishes or [])
    if not wishes:
        return {}, []
    from .common import part_zero
    from .edits import parse_span
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    lines = {ln.get('n'): ln for ln in load_json(Path(pdir) / 'transcript' / 'sentences.json') or []}
    sources = project.get('sources') or []
    fps = float(rate(timeline['fps']))
    out, lost = {}, []
    parts = {}                                          # the recording's parts: number -> (path, its file's first second)
    for m in timeline['media'].values():
        if m.get('kind') in (None, 'raw') and m.get('path') and not m.get('polish'):
            k = int(m.get('part') or 0)
            parts[k] = (m['path'], sources[k] if k < len(sources) else {})
    for wish in wishes:
        text = str(wish).strip()
        hit, inside = LINES_RE.match(text), PART_RE.match(text)
        if hit:
            a, b = int(hit.group(1)), int(hit.group(2) or hit.group(1))
            ls = [lines[n] for n in range(min(a, b), max(a, b) + 1) if n in lines]
            if not ls or not words:
                lost.append(text)
                continue
            t0, t1 = words[ls[0]['i0']]['s'], words[ls[-1]['i1']]['e']
        else:
            try:
                span = parse_span(inside.group(2) if inside else text)
            except SystemExit:
                span = None
            if not span:
                lost.append(text)
                continue
            t0, t1 = span
        found = False
        for k, (path, src) in parts.items():
            if inside:
                if k != int(inside.group(1)) - 1:
                    continue
                a, b = t0, t1
            else:                                       # the time of all the recordings, one after another -> this file's
                zero, first = part_zero(src), float(src.get('offset') or 0.0)
                a, b = max(t0, first) - zero, min(t1, first + float(src.get('duration') or 1e9)) - zero
            if b > a:
                out.setdefault(path, []).append([int(round(a * fps)), int(round(b * fps))])
                found = True
        if not found:
            lost.append(text)
    return {path: to_the_cuts(timeline, path, spans) for path, spans in out.items()}, lost


def to_the_cuts(timeline, path, spans):
    """Spans whose edge is within SNAP_S of the edge of a clip on V1 grow to that edge."""
    fps = float(rate(timeline['fps']))
    near = int(round(SNAP_S * fps))
    out = [list(x) for x in join(spans)]
    for it in timeline['tracks']['V1']:
        if (timeline['media'].get(it.get('media')) or {}).get('path') != path:
            continue
        a, b = int(round(float(it['src_in']) * fps)), int(round(float(it['src_out']) * fps))
        for x in out:
            if x[0] < b and x[1] > a:                   # it plays in this clip
                if 0 < x[0] - a <= near:
                    x[0] = a
                if 0 < b - x[1] <= near:
                    x[1] = b
    return join(out)


def tile(span, soft, must, leave, have):
    """The parts one stretch of the copy is made of: [[a, b, 'blur' or 'sharp'], ...] from its first frame to its last, or
    None when nothing in it is blurred (it stays out of the copy: the recording itself is shown). have: {'blur': spans,
    'sharp': spans} made before: a blurred one is used again wherever it lies (under a clip it does no harm) but not over
    `leave`, a sharp one unless he is seen in it now (`must`)."""
    fa, fb = span
    if not common_to([[fa, fb]], soft):
        return None
    out = []
    for kind, never in (('blur', leave), ('sharp', must)):
        for a, b in sorted(have.get(kind) or [], key=lambda x: x[0] - x[1]):
            if a >= fa and b <= fb and not common_to([[a, b]], never) and not any(a < y and b > x for x, y, _ in out):
                out.append([a, b, kind])
    for a, b in without([[fa, fb]], [x[:2] for x in out]):
        blur = common_to([[a, b]], soft)
        out += [[x, y, 'blur'] for x, y in blur] + [[x, y, 'sharp'] for x, y in without([[a, b]], blur)]
    return sorted(out)
