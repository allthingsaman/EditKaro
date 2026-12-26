"""The owner's rules for the picture (EK-019, his review of a finished edit, 2026-12-23).

  * No strict share for the face: "There is no strict rule for that. If in video the references and b-roll is required,
    we should use that." How much of the video his face is on screen is a number `broll --place` and the storyboard show
    (face_line); nothing is left out because of it. Settings "face_share_rule": true = the rule before (about 60 % face:
    broll.face_first's NOTEs, the critic's facts, a line in the helpers' inputs).
  * B-roll is full screen: "Use full screen for that. That would make video look more premium." A small picture beside his
    face (a corner, a box) stays small only when he asked for it: "asked": true on the place (full_screen, called by
    `broll --check`; polish.json's "pip" the same). Settings "corner_pictures": true = as before.
  * B-roll to the end: "You used less b-roll as we are going to the end of the video." The planners are told where the
    quarters of the video are, `broll --check` and `--place` count the pictures in each, and a last quarter with under
    half the average gets a NOTE (to_the_end, quarters, quarter_lines).
"""
from fractions import Fraction

from .common import fmt_ts, rate, settings

RULE = ('FACE SHARE RULE (his setting): his face on screen about 60 % of the video; at most about 60 % full-screen clips in '
        'any minute; no run of clips over about 8 s: his face comes back between them.')


def share_rule():
    """Is the old face-share rule on (settings "face_share_rule")?"""
    return settings().get('face_share_rule', False) is True


def rule_lines():
    """The rule's line for the planner's and the critic's inputs; [] when it is off (the default)."""
    return [RULE] if share_rule() else []


def clips_share(timeline):
    """How much of the video full-screen clips cover (0-1); None without a length."""
    total = Fraction(timeline.get('frames') or 0) / rate(timeline['fps'])
    if total <= 0:
        return None
    covered, end = Fraction(0), Fraction(0)
    for a, n in sorted((it['rec_f'], it['len_f']) for it in timeline['tracks'].get('V2') or []
                       if it.get('layout', 'full') == 'full'):
        a, b = Fraction(a) / rate(timeline['fps']), Fraction(a + n) / rate(timeline['fps'])
        covered += max(Fraction(0), min(b, total) - max(a, end))
        end = max(end, min(b, total))
    return float(covered / total)


def face_line(timeline):
    """"your face is on screen 54 % of the video, full-screen clips 46 %": a number for him to look at, or ''."""
    if not timeline['tracks'].get('V2') or timeline.get('gaming') or timeline.get('voice_only'):   # (a game, or only a voice)
        return ''
    clips = clips_share(timeline)
    if clips is None:
        return ''
    pct = round(clips * 100)
    return f'your face is on screen {100 - pct} % of the video, full-screen clips {pct} %'


# ---------------------------------------------------------------- full screen, unless he asked for a small picture

SMALL = ('corner', 'side')                       # (a ring or a pile of photos is only ever planned when he asks for one)
FACE_MARKS = ('setup', 'punchline', 'sarcasm', 'sincere')     # the lines whose point is his face


def corner_pictures():
    """Are small pictures beside his face planned without being asked for (settings "corner_pictures")?"""
    return settings().get('corner_pictures', False) is True


def small_before(plan):
    """The places an earlier `broll --check` already kept small ({id}): an edit he has seen stays as he saw it."""
    return {it.get('id') for it in (plan or {}).get('items') or [] if it.get('layout') in SMALL and 'at' in it}


def full_screen(items, before=()):
    """Turns small pictures full screen in place, but not one he asked for ("asked": true), one an earlier check kept, or
    any with settings "corner_pictures": true; a place turned earlier goes back when he asks. -> [ids turned]."""
    turned = []
    for it in items:
        if corner_pictures() or it.get('asked'):
            if it.get('layout_was') and it.get('layout') == 'full':
                it['layout'] = it.pop('layout_was')
        elif it.get('layout') in SMALL and it.get('id') not in before:
            it['layout_was'], it['layout'] = it['layout'], 'full'
        if it.get('layout_was') and it.get('layout') == 'full':
            turned.append(it.get('id'))
    return turned


def full_screen_notes(items, turned, marks=None):
    """The NOTEs of `broll --check` about them: which, how to keep one small, and the ones now over his face on a joke or
    a sincere line. marks: the reader's, by line number."""
    if not turned:
        return []
    out = [f"{len(turned)} small picture{'s' if len(turned) != 1 else ''} beside his face made full screen: "
           f"{', '.join(turned)} (he asked for one there? \"asked\": true on it keeps it small)"]
    hide = []
    for it in items:
        n = str((it.get('anchor') or {}).get('line') or '').lstrip('Ll')
        mark = ((marks or {}).get(int(n)) or (None,))[0] if n.isdigit() else None
        if it.get('id') in turned and mark in FACE_MARKS and not it.get('dropped'):
            hide.append(f"{it['id']} (L{n}, {mark})")
    if hide:
        out.append(f"now over his face on a line that needs it: {', '.join(hide)}: put it right after the line, or leave "
                   'it out')
    return out


def small_by_polish(p, was_side=()):
    """May polish.json's "pip" entry p put its clip in a box beside his face? Only when he asked, or it already was."""
    return corner_pictures() or bool(p.get('asked')) or p.get('plan') in was_side


# ---------------------------------------------------------------- B-roll to the end of the video

THIN = 0.5                                       # the last quarter: under this much of the average is thin
FEW = 8                                          # ... in a video with at least this many pictures


def picture_times(items):
    """When the plan's pictures come (seconds in the clean video): a ring of photos once, no GIF slots."""
    out, rings = [], set()
    for it in items:
        if it.get('type') not in ('broll', 'insert', 'face_cover') or it.get('dropped') or it.get('removed_by_you') \
                or it.get('at') is None:
            continue
        ring = it.get('layout') == 'ring' and (it.get('ring') or 'R1')
        if ring in rings:
            continue
        if ring:
            rings.add(ring)
        out.append(float(it['at']))
    return out


def quarters(times, total):
    """How many of them start in each quarter of the video: [n, n, n, n]."""
    n = [0, 0, 0, 0]
    for t in times:
        n[min(3, max(0, int(4 * t / total)))] += 1
    return n


def quarter_lines(times, total, what='planned'):
    """[the count for each quarter, and a NOTE when the last one is thin] for `broll --check` and `--place`."""
    if not times or not total or total <= 0:
        return []
    n = quarters(times, total)
    out = [f"pictures {what} in each quarter of the video: {', '.join(map(str, n))}"]
    if sum(n) >= FEW and n[3] < THIN * sum(n) / 4:
        out.append(f"NOTE the end is thin: {n[3]} of {sum(n)} pictures after {fmt_ts(total * 3 / 4)}, under half the average of a "
                   'quarter. He wants B-roll to the end: every film, person and scene he names there gets its picture (not his '
                   'verdict or goodbye)')
    return out


def to_the_end(total, items=()):
    """The planners' line: where the last quarter starts, and what a plan before had in each quarter."""
    if not total or total <= 0:
        return []
    n = quarters(picture_times(items), total)
    return [f'TO THE END: the video is {fmt_ts(total)} long; its last quarter starts at {fmt_ts(total * 3 / 4)}. Plan pictures there '
            'as fully as in the first ("You used less b-roll as we are going to the end of the video")'
            + (f"; the plan before had {', '.join(map(str, n))} in the four quarters" if sum(n) else '')]
