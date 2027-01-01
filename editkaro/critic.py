"""The critic before you see the edit (1.4.0: phase 2 of the plan in docs/plans/editor-that-understands.md).

    python run.py critic <project>                   round 1: pictures of the finished edit (no render), the words said
                                                     under each, facts from code, the critic's input
    python run.py critic <project> --check           checks the critic's review and merges it: critic/fixes.json
    python run.py critic <project> --second          a second, fresh look where only one critic saw a serious problem
    python run.py critic <project> --skip X3 --why "..."   a fix Claude won't make (it goes against the plan or your
                                                     words): it goes to your list instead
    python run.py critic <project> --again           the next round: new pictures only where the edit changed (2.0.0:
                                                     while the score is under 9.5, at most 3 rounds of fixes)
    python run.py critic <project> --stop            stop the rounds now ("enough, show me"): what is open goes to you,
                                                     with the score (--why "...": the reason, in his words when he said it)
    python run.py critic <project> --status          the score, what was fixed, and what goes to you ("I'm not sure
                                                     about these")

After polish (`polish --build`) and before the storyboard, a fresh `editkaro-critic` helper looks at the edit as it
will look: a picture at every change and every few seconds between (the storyboard's stills: your frame with its zoom,
the clip full screen or in its box, the text, the effects, the blur), with the time and the words said there under
each, and a strip of pictures where something moves. It checks a fixed list (must / should / could fix), sees the
approved plan and your rules, and never the planner's or the judges' reasons (they pull its opinion: ClipKaro's
lesson). Code measures what it can and hands it over as facts: your face on screen each minute, long runs of clips, a
joke under a full-screen clip, a described scene with a short clip or none, the same stretch of a source twice, a
film's title without its clip, text over your face or cut off at the edge, black or empty pictures, purple cards left;
2.0.0: a cut inside a word, a busy minute of sounds, music not lower under your voice, a long stretch with nothing
new on screen.

A "must fix" stands when code measured it or a second fresh critic saw it too (`--second`); otherwise it goes to you.
Put right before anybody looked a second time? Then `--again` goes on, and the next round's critic is that second look.
Claude fixes the must and should problems with the usual steps (plan.json, the picks, polish.json; then `broll
--place` and `polish --build`), and `--again` looks only at what changed. "Could fix" is taste: listed for you, never
changed by itself.

2.0.0, the score (the owner's rule: an edit is fixed until it scores 9.5): after each round code adds up the problems
still open into a score out of 10 for each of six areas (the cut, the sound, B-roll, the picture and graphics, the
story and the opening, your rules). Every area starts at 10; a must costs 3 points, a should 1 (half when the critic
isn't sure, or only one critic saw a must), taste nothing; in a video longer than 10 minutes each costs that much per
10 minutes. The score is the six areas' average, and at most 9.0 while a must is left. Under 9.5 (settings
"min_score"), Claude fixes the list and the critic looks again at what changed, at most 3 rounds of fixes (settings
"max_fix_rounds"); then it stops with the honest score, and what is still open goes to you next to the storyboard.
The critic itself never sees the score (it would pull its opinion). 1.4.0's way back (one round of fixes, whatever the
score): "min_score": 10, "max_fix_rounds": 1.

EK-053: that score says how clean the edit is, and nothing about fun. A gaming video made to entertain has a second mark, from
strangers who watch it beside the critic (strangers.py, funscore.py); its rounds end when both reach "min_score", or with both told.

The switch: settings "critic": false (or "no critic" in your message) skips it.
"""
import argparse
import datetime
import hashlib
import json
import math
import shutil
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

from . import funscore, gameviews, modes, oldsources, strangers, twoviews, voiceonly
from .common import die, film_of, fmt_ts, load_json, named_by_content, project_dir, rate, save_json, within
from .pictures import rule_lines, share_rule

TW, TH = 320, 180                 # a picture on the sheet (a vertical video: 180 x 320)
LABEL_H = 48                      # the time and the words under it
COLS, ROWS = 4, 4                 # 16 pictures a sheet (a vertical video: 6 x 2)
V_COLS, V_ROWS = 6, 2
FILL_S = 5.0                      # at least one picture every 5 s
NEAR_S = 0.5                      # pictures closer than this are one
LONG_CLIP_S = 3.0                 # a clip this long gets a picture near its end too (an end card, a logo, another film)
STRIP_N = 6                       # something that moves (an effect, a ring of photos, a fast run of clips): 6 pictures
STRIP_S = 2.0                     # ... over 2 s
FAST_CLIP_S = 1.5                 # three full-screen clips this short ...
FAST_WINDOW_S = 4.0               # ... starting within 4 s: a fast run
SAID_S = 1.5                      # the words said within 1.5 s of a picture are printed under it
BLACK_TOP = 24                    # black: even its brightest spots (99.9 %, softened) under this (0-255); a dark night
                                  # scene with one glowing light in it reaches 50 or more
FLAT_SPREAD = 10                  # empty: one flat colour (brightest and darkest spots this close)
COVER_SHARE = 0.5                 # a joke line under a full-screen clip for more than half of it
EXPLAIN_MIN_S = 4.0               # a described scene or an explanation this long ...
SHORT_SHARE = 0.5                 # ... with pictures over less than half of it: too short
TEXT_ON_FACE = 0.2                # a pop-up over a fifth of the face's box
EDGE_PX = 2                       # a pop-up this close to the frame's edge is cut off
PART_MIN = 15.0                   # a part for one critic: 15 minutes of the edit (20 s over each edge)
WORKERS = 3                       # pictures drawn at once (each a 4K decode)
LIMITS = {'what': 200, 'fix': 160, 'why': 160, 'seen': 400, 'good': 160}

# The fixed list (the plan, deliverable 8). The kind decides how bad, not the critic: taste never becomes a fix.
KINDS = {
    'wrong_subject': ('must', 'the wrong character, person or film for what he says'),
    'black_or_empty': ('must', 'a black or empty picture'),
    'proof_mismatch': ('must', 'the words marked on a page do not prove what he says there'),               # EK-025
    'card_left': ('must', 'a purple card or an empty GIF slot left'),
    'text_over_face': ('must', 'text or a small picture over his face'),
    'text_cut_off': ('must', 'text cut off at the edge'),
    'face_on_punchline': ('must', 'his face covered while he lands a joke (or a sincere line)'),
    'logo_or_other_film': ('must', 'a studio logo, an end card, a channel\'s mark or another film inside a clip'),
    'hook_spoils': ('must', 'the opening gives away the ending the video builds to'),
    'mood_mismatch': ('should', 'a clip\'s mood against the line (grim under a joke, silly under a sincere line)'),
    'repeat': ('should', 'the same shot twice, or two very similar clips in a row'),
    'face_gone': ('should', 'his face gone for more than about 10 s, or clips taking over a minute'),   # EK-019: only
    #                                                                       with settings "face_share_rule": true
    'unrelated_clip': ('should', 'a full-screen clip that has nothing to do with what he says there'),      # EK-019
    'clip_too_short': ('should', 'a clip much shorter than its explanation, or a described scene with no picture'),
    'watermark': ('should', 'a watermark, subtitles or a caption over the subject'),
    'title_without_clip': ('should', 'a film\'s title on screen without its clip'),
    'film_not_named': ('should', 'a documentary: a film scene without its film\'s name on screen (it may be taken for real)'),    # EK-032
    'map_wrong': ('must', 'a map: a name spelled wrong, a place in the wrong land or in the sea, names on each other, another year than he says'),
    'retake_left': ('should', 'the same line said twice in a row (a retake left in)'),           # 2.0.0
    'slow_start': ('should', 'the opening takes long to get to the point'),                       # 2.0.0
    # EK-028: only in a gaming video (his webcam over the game)
    'made_up_reaction': ('must', 'his face large where he only talks: no laugh, shock or cheer there'),
    'missed_reaction': ('should', 'a real laugh, shock or cheer, and his face stayed small'),
    'action_cut': ('must', 'a cut inside a fight, a fail or a line of the game\'s characters'),
    'quiet_left': ('should', 'a long stretch left in where nothing happens in the game and he says nothing'),
    # EK-029: only with two recordings at once (his camera and his screen, or two people)
    'private_seen': ('must', 'an e-mail address, a key, a phone number or a message on his screen that can be read'),
    'wrong_view': ('should', 'the view does not show what the words are about, or who is talking'),
    'covers_work': ('should', 'he in the corner (or a pop-up) hides what he works on'),
    'random_zoom': ('could', 'a zoom that feels random'),
    'sound_too_much': ('could', 'a sound that may be too much'),
    'effect_idea': ('could', 'a place where an effect would help'),
    'other': ('could', 'anything else worth a look'),
    # EK-018: measured by code only. A could: it costs no points, because a better copy is not always to be found
    'low_quality': ('could', 'a low-quality clip: small, soft, another channel\'s watermark, or filmed in a cinema'),
    # 2.0.0: measured by code only (they come to the critic as facts)
    'cut_in_word': ('must', 'a cut inside a word'),
    'too_many_sounds': ('should', 'too many sounds in one minute'),
    'music_too_loud': ('should', 'the music not lower under his voice'),
    'nothing_new': ('should', 'a long stretch with nothing new on screen'),
    # 2.1.0: measured by code only (the cut's own check: a fumble the cut kept, a join heard wrong)
    'fumble_left': ('should', 'a fumble the cut kept: a broken sentence, the same idea twice, a stumble'),
    'join_heard': ('should', 'a join where a listening pass heard a word cut off or one that is not in the words'),
}
SAME = {'wrong_subject': 'subject', 'logo_or_other_film': 'subject'}   # two critics naming either agree

# 2.0.0, the score (the owner's rule, 13 Dec 2026: an edit scores itself and is fixed until it reaches 9.5). Each kind
# belongs to one of six areas; code adds up what is still open (the critic gives kinds, never a number: an AI judge's
# 1-10 is poorly calibrated, a fixed list with weights added up by code can be traced: docs/research.md, section 27).
AREAS = {
    'cut': ('the cut', ('retake_left', 'cut_in_word', 'fumble_left', 'join_heard', 'action_cut', 'quiet_left')),
    'sound': ('the sound', ('too_many_sounds', 'music_too_loud', 'sound_too_much')),
    'broll': ('B-roll', ('wrong_subject', 'proof_mismatch', 'black_or_empty', 'card_left', 'logo_or_other_film', 'mood_mismatch',
                         'unrelated_clip', 'repeat', 'watermark', 'low_quality', 'map_wrong')),
    'picture': ('the picture and graphics', ('text_over_face', 'text_cut_off', 'nothing_new', 'random_zoom',
                                             'effect_idea', 'made_up_reaction', 'missed_reaction', 'private_seen', 'wrong_view',
                                             'covers_work')),
    'story': ('the story and the opening', ('hook_spoils', 'slow_start', 'other')),
    'rules': ('his rules', ('face_on_punchline', 'face_gone', 'clip_too_short', 'title_without_clip',
                             'film_not_named')),
}
AREA_OF = {k: a for a, (_, ks) in AREAS.items() for k in ks}
COST = {'must': 3.0, 'should': 1.0, 'could': 0.0}   # points off its area (translation scoring's 1 / 5 / 10-25 idea,
UNSURE = 0.5                      # gentler); "sure": false, or a must only one critic saw, costs half a should
PER_S = 600.0                     # a video longer than 10 minutes: each problem costs that much per 10 minutes
MUST_CAP = 9.0                    # a must still open: the score is at most this
MIN_SCORE = 9.5                   # settings "min_score": under it, fix and look again
MAX_FIX_ROUNDS = 3                # settings "max_fix_rounds": rounds of fixes after the first look
DUCK_MIN_DB = 6.0                 # the music at least this much lower while he speaks (as qa checks)
YOURS_NOTE = 'your own picture (the best you found): not scored'   # 2.1.0
FREE_NOTES = ('not changed:', 'the critic thinks it is fine here', YOURS_NOTE)   # on his list, costing nothing
WHERE = {'full': 'full screen', 'side': 'in a box beside him', 'corner': 'small, in a corner',
         'ring': 'small, one of a ring of photos around him'}


def cdir(pdir, rnd=None):
    d = Path(pdir) / 'critic' / (f'r{rnd}' if rnd else '')
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sec(f, fps):
    return float(Fraction(f) / fps)


def _frame(t, fps):
    return int(round(Fraction(t).limit_denominator(100000) * fps))


def _span(it, fps):
    a = _sec(it['rec_f'], fps)
    return a, a + _sec(it['len_f'], fps)


def _covers(it, f):
    return it['rec_f'] <= f < it['rec_f'] + it['len_f']


def cover(spans, a, b):
    return sum(max(0.0, min(y, b) - max(x, a)) for x, y in spans)


def _plain(s):
    return ''.join(ch for ch in str(s or '') if ch.isprintable() and ch not in '​‌‍﻿').strip()


def full_spans(timeline):
    """The stretches a full-screen clip covers his face (as broll.face_first counts them)."""
    fps = rate(timeline['fps'])
    return sorted(_span(it, fps) for it in gameviews.broll_tracks(timeline).get('V2') or []
                  if it.get('layout', 'full') == 'full')


# ---------------------------------------------------------------- what is on screen at a second (facts, no reasons)

def source_words(pdir, m, index):
    """Where a clip comes from, as facts (the source's title and channel), never what the planner wanted from it."""
    a = index.get(m.get('asset')) or {}
    p = Path(m.get('path') or '')
    if m.get('path') and within(p.resolve(), (Path(pdir) / 'mine').resolve()):
        return f'his own file {p.name}'
    if '(your recording)' in str(m.get('asset') or ''):     # 1 January 2027: plan.json "stream" (streamclip.py)
        return 'another moment of his own recording (the game from there, his webcam from here)'
    if a.get('title'):
        ch = _plain(a.get('channel'))[:40]
        return f'from "{_plain(a["title"])[:80]}"' + (f" ({ch}{', official' if a.get('official') else ''})" if ch else '')
    return f"from {a['source']}" if a.get('source') else 'a file'


def _shown(m):
    """EK-020: which picture file this is, for the fingerprint: its name when that says what is in it (a text or graphic
    with other words has another one), else its time stamp too (projects built before)."""
    p = Path(m.get('path') or '')
    return p.name if named_by_content(p) else (p.name, p.stat().st_mtime if p.is_file() else 0)


def on_screen(pdir, timeline, t, index):
    """(the words for what is on screen and heard at clean second t, the ids there, a fingerprint of the picture)."""
    fps = rate(timeline['fps'])
    f = _frame(t, fps)
    tr = timeline['tracks']
    out, ids, sig = [], [], []
    v1 = next((it for it in tr['V1'] if _covers(it, f)), None)
    if v1:
        sig.append(('V1', timeline['media'][v1['media']].get('path'), round(v1['src_in'] + t - _sec(v1['rec_f'], fps), 1)))
    full = False
    for it in tr.get('V2') or []:
        if not _covers(it, f) or it.get('view'):        # (EK-028: the blurred game behind his large face is no clip)
            continue
        m = timeline['media'][it['media']]
        a, b = _span(it, fps)
        lay = it.get('layout', 'full')
        bx = it.get('box') or {}
        where = ('as a band, his face visible' if bx.get('band') else
                 'one more photo of a pile that ends up covering the screen' if bx.get('pile') else
                 'one more photo of a wall that ends up covering the screen' if bx.get('cover') else WHERE.get(lay, lay))
        pic = bool(it.get('still')) or m.get('kind') == 'still'
        pos = float(m.get('offset') or 0) + it['src_in'] + (t - a)
        out.append(f"{'picture' if pic else 'clip'} {it.get('plan')} {where}, {b - a:.1f} s ({fmt_ts(a)}-{fmt_ts(b)}), "
                   + source_words(pdir, m, index) + ('' if pic else f', at {fmt_ts(pos)} of it'))
        ids.append(it.get('plan'))
        full = full or lay == 'full'
        sig.append(('V2', m.get('path'), 0 if pic else round(it['src_in'] + t - a, 1), lay,
                    json.dumps(it.get('box'), sort_keys=True)))
    if not v1:
        out.insert(0, 'NOTHING from his recording here')
    elif not full:
        view = gameviews.on_screen(timeline, f) or twoviews.on_screen(timeline, f)     # EK-028: the game, his face large, or the game
        #                                                                         closer; EK-029: which of two recordings
        out[:0] = view[0] if view else ['him']
        ids[:0] = view[1] if view else []
    z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f < z['f1'] and z['scale'] > 1.0), None)
    if z:
        sig.append(('Z', z['scale'], z.get('cx'), z.get('cy')))
        if z.get('kind') != 'jump' and not full and not z.get('game'):
            out.append(f"punch-in {z['scale'] * 100:.0f} %")
            ids.append(f"Z{z['beat']}" if z.get('beat') is not None else 'zoom')
    for it in tr.get('V3') or []:
        if _covers(it, f):
            out.append(f'text {it.get("id")} "{it.get("text")}"')
            ids.append(it.get('id'))
            sig.append(('V3', it.get('id'), it.get('text'), _shown(timeline['media'][it['media']])))
    if any(_covers(it, f) for it in tr.get('V4') or []):
        out.append('the logo')
        sig.append(('V4',))
    for it in tr.get('V5') or []:
        if it.get('view'):                              # (named above; its picture is part of the fingerprint)
            if _covers(it, f):
                sig.append(('V5', it['view'], round(t - _sec(it['rec_f'], fps), 1)))
        elif _covers(it, f):
            out.append(f"effect {it.get('id')} {str(it.get('label') or '').split(' ', 1)[-1]}")
            ids.append(it.get('id'))
            sig.append(('V5', it.get('id'), round(t - _sec(it['rec_f'], fps), 1), _shown(timeline['media'][it['media']])))
    for it in tr.get('V6') or []:                       # 2.0.0: a moving graphic
        if _covers(it, f):
            out.append(f"graphic {it.get('id')} {it.get('graphic') or ''}".rstrip())
            ids.append(it.get('id'))
            sig.append(('V6', it.get('id'), round(t - _sec(it['rec_f'], fps), 1), _shown(timeline['media'][it['media']])))
    for mk in timeline['markers']:
        if mk.get('by') == 'broll' and mk['color'] in ('purple', 'blue') and \
                mk['frame'] <= f < mk['frame'] + int(float(mk.get('dur') or 2.0) * float(fps)):
            out.append(f"PURPLE CARD {mk.get('id')} (a picture is still missing)" if mk['color'] == 'purple'
                       else f"an empty GIF slot {mk.get('id')}")
            ids.append(mk.get('id'))
            sig.append(('MK', mk.get('id'), mk['color']))
    for it in tr.get('A3') or []:
        if _covers(it, f):
            out.append(f"sound {it.get('id')} {it.get('mood') or ''} (from {fmt_ts(_sec(it['rec_f'], fps))})".replace('  ', ' '))
            ids.append(it.get('id'))
            sig.append(('A3', it.get('id'), it.get('source'), it['rec_f']))
    playing = next((it for it in tr.get('A2') or [] if _covers(it, f)), None)
    if playing:
        out.append(f"{playing['mood']} music (a moment's own)" if playing.get('kind') == 'fun_music' else 'music under him')
    for d in timeline.get('transitions') or []:
        if abs(float(d['t']) - t) < 0.6:
            out.append('a dip to black')
    return out, [i for i in ids if i], hashlib.md5(json.dumps(sig, default=str).encode()).hexdigest()[:12]


# ---------------------------------------------------------------- where the pictures go

def tile_times(timeline, beat_list):
    """[(clean second, strip id or '')]: every beat, the start and end of each clip, strips where things move, and
    at least one every FILL_S."""
    fps = rate(timeline['fps'])
    total = float(timeline['duration'])
    plain, strips = [], []
    for b in beat_list:
        if 'still_t' in b:                              # the cold open's beat: its picture is at its own place later
            continue
        plain.append(b['t'] + min(0.4, max(0.0, (b['end'] - b['t']) / 2)))
    v2 = sorted(timeline['tracks'].get('V2') or [], key=lambda it: it['rec_f'])
    for it in v2:
        a, b = _span(it, fps)
        plain.append(a + min(0.3, (b - a) / 2))
        if b - a >= LONG_CLIP_S:
            plain.append(b - 0.35)
    from . import gameviews
    moved = [it for it in gameviews.face_views(timeline) if it.get('move')] if gameviews.on(timeline) else []
    for it in (timeline['tracks'].get('V5') or []) + moved:     # (EK-030: the picture moving to his webcam too)
        a, b = _span(it, fps)
        if str(it.get('view') or '').startswith('Z'):    # (EK-028: his webcam over a closer game: nothing moves in)
            plain.append(a + (b - a) / 2)
            continue
        strips.append((it.get('id') or 'effect', a, min(b, a + STRIP_S)))
    seen = set()
    for it in sorted(timeline['tracks'].get('V6') or [], key=lambda x: x['rec_f']):   # 2.0.0: a graphic's arrival
        if it.get('id') not in seen:
            seen.add(it.get('id'))
            a, b = _span(it, fps)
            strips.append((it.get('id') or 'graphic', a, min(b, a + STRIP_S)))
    full = [_span(it, fps) for it in v2 if it.get('layout', 'full') == 'full']
    k = 0
    while k + 2 < len(full):                            # a fast run: three short full-screen clips within 4 s
        run = full[k:k + 3]
        if all(b - a < FAST_CLIP_S for a, b in run) and run[2][0] - run[0][0] <= FAST_WINDOW_S:
            strips.append((f'fast-{fmt_ts(run[0][0])}', run[0][0], min(total, run[0][0] + STRIP_S)))
            k += 3
        else:
            k += 1
    ring = [_span(it, fps) for it in v2 if it.get('layout') == 'ring']
    k = 0
    while k < len(ring):                                # a ring of photos building up
        j = k
        while j + 1 < len(ring) and ring[j + 1][0] - ring[j][0] <= 1.5:
            j += 1
        if j - k >= 2:
            strips.append((f'ring-{fmt_ts(ring[k][0])}', ring[k][0], min(total, ring[k][0] + STRIP_S)))
        k = j + 1
    end = max(0.0, total - 0.05)
    kept = []
    for sid, a, b in strips:
        step = max(0.0, (b - a - 0.1)) / (STRIP_N - 1)
        kept += [(min(end, a + 0.05 + n * step), sid) for n in range(STRIP_N)]
    marks = sorted([min(end, max(0.0, t)) for t in plain] + [0.0, end])
    for x, y in zip(marks, marks[1:]):
        n = int((y - x) // FILL_S)
        plain += [x + (y - x) * j / (n + 1) for j in range(1, n + 1)]
    for t in sorted(min(end, max(0.0, t)) for t in plain):
        if all(abs(t - u) >= NEAR_S for u, _ in kept):
            kept.append((t, ''))
    return sorted(kept)


def _said_index(pdir, timeline):
    """(words, rows, [(clean start, clean end, word)]) of the kept words."""
    from .polish import _lines, word_span
    words, rows = _lines(pdir, timeline)
    spoken = []
    for r in rows:
        for k in r[1]:
            a, b = word_span(timeline, words[k])
            spoken.append((a, b, words[k]['w']))
    return words, rows, spoken


def make_tiles(pdir, timeline):
    """The pictures of the edit: [{'n', 't', 'beat', 'line', 'said', 'strip', 'screen', 'ids', 'sig'}]."""
    from . import assets
    from .reader import line_marks
    from .storyboard import beats
    bs = beats(pdir, timeline)
    index = (assets.index() or {}).get('assets') or {}
    words, rows, spoken = _said_index(pdir, timeline)
    lm = line_marks(pdir)
    out = []
    for n, (t, strip) in enumerate(tile_times(timeline, bs), 1):
        b = ([x for x in bs if x['t'] <= t + 1e-6 and 'still_t' not in x] or bs[:1])[-1]
        r = next((r for r in rows if r[2] - 0.15 <= t <= r[3] + 0.15), None)
        said = ' '.join(w for a, c, w in spoken if a < t + SAID_S and c > t - SAID_S)
        screen, ids, sig = on_screen(pdir, timeline, t, index)
        ln = r[0]['n'] if r else None
        out.append({'n': n, 't': round(t, 3), 'beat': b['n'], 'line': f'L{ln}' if r else None,
                    'mark': (lm.get(ln) or (None,))[0] if r else None, 'said': said, 'strip': strip,
                    'screen': screen, 'ids': ids, 'sig': sig})
    return out


def draw_tiles(pdir, timeline, tiles, quiet=False):
    """Each tile's picture (the storyboard's still: no render), kept in critic/tiles/<fingerprint>-<time>.jpg."""
    from .storyboard import still
    d = cdir(pdir) / 'tiles'
    d.mkdir(exist_ok=True)
    cache = {}
    todo = [tl for tl in tiles if not (d / f"{tl['sig']}-{tl['t']:.2f}.jpg").exists()]
    if todo:
        from .fit import measure                        # EK-020: the clips' black bars, as export cuts them
        measure(timeline, Path(pdir) / 'resolve' / 'fit')
        still(pdir, timeline, todo[0]['t'], cache)       # the blur map and the overlays: once, before the threads
    if not quiet and todo:
        print(f'-> drawing {len(todo)} picture(s) of the edit (no render) ...', flush=True)

    def one(tl):
        p = d / f"{tl['sig']}-{tl['t']:.2f}.jpg"
        if not p.exists():
            still(pdir, timeline, tl['t'], cache).save(p, quality=85)
        return p
    with ThreadPoolExecutor(WORKERS) as ex:
        paths = list(ex.map(one, tiles))
    for tl, p in zip(tiles, paths):
        tl['file'] = p.name
    return paths


def opening_sig(timeline):
    """A gaming video's opening as it is now ('' without one): another part, another word on it, and it is looked at again."""
    if not timeline.get('cold_open') or not gameviews.on(timeline):
        return ''
    return 'opening-' + hashlib.md5(json.dumps(timeline['cold_open'], sort_keys=True, default=str).encode()).hexdigest()


def opening_tiles(pdir, timeline, tiles):
    """The opening of a gaming video as it really plays: black and white, its label, his words on the screen. It is a copy in front of the video, so the
    pictures of the clean cut never showed it, and only the opening's own look saw it (31 Dec 2026). [{'n': 'O1', 't': the finished video's second,
    'same': the picture of that moment at its own place, 'said', 'file' ...}]; [] without one."""
    from .storyboard import still
    from .timeline import cold_open_parts
    co = timeline.get('cold_open')
    if not tiles or not opening_sig(timeline):
        return []
    parts, spoken = cold_open_parts(co), _said_index(pdir, timeline)[2]
    whole = sum(float(p['t1']) - float(p['t0']) for p in parts)
    step, cache, out, before = max(OPENING_EVERY_S, whole / (2 * COLS * ROWS - len(parts))), {}, [], 0.0
    d = cdir(pdir) / 'tiles'
    d.mkdir(parents=True, exist_ok=True)
    for p in parts:
        a, b = float(p['t0']), float(p['t1'])
        n = max(1, int(round((b - a) / step)))
        for k in range(n):
            t = a + (b - a) * (k + 0.5) / n
            same = min(tiles, key=lambda x: abs(x['t'] - t))
            name = f'open-{len(out) + 1:02d}.jpg'
            still(pdir, timeline, t, cache, front=True).save(d / name, quality=85)
            out.append({'n': f'O{len(out) + 1}', 't': round(before + t - a, 2), 'beat': same['beat'], 'line': same.get('line'), 'same': same['n'], 'file': name,
                        'said': ' '.join(w for x, y, w in spoken if max(a, t - SAID_S) < y and x < min(b, t + SAID_S))})
        before += b - a
    return out


def opening_rows(opening):
    return ['', 'THE OPENING AS IT PLAYS, before picture #1 (seconds of the finished video; its label and its words are drawn on the pictures; = is the same moment at its own place, '
                'without them). Something wrong here: name it by its O number:'] + \
        [f"#{x['n']:<4} {fmt_ts(x['t'])} = #{x['same']}" + (f'  "{x["said"]}"' if x['said'] else '  (no words)') for x in opening]


def _named_there(opening):
    return {'opening': {x['n']: x['same'] for x in opening}} if opening else {}


def in_the_opening(doc, packet):
    """A problem named by a picture of the opening ("O3") gets the number of the same moment at its own place, and says where it was seen."""
    names = packet.get('opening') or {}
    for x in (doc.get('problems') or [] if isinstance(doc, dict) else []):
        n = str(x.get('tile') or '').lstrip('#').upper()
        if n in names:
            x['tile'], x['of_opening'] = names[n], True
    return doc


def blank(img):
    """'black' | 'empty' (one flat colour) | None, for a clip's own frame (no text over it)."""
    import numpy as np
    from PIL import ImageFilter
    g = np.asarray(img.convert('L').filter(ImageFilter.BoxBlur(2)), dtype=float)
    lo, top = float(np.percentile(g, 1)), float(np.percentile(g, 99.9))
    return 'black' if top < BLACK_TOP else 'empty' if top - lo < FLAT_SPREAD else None


def write_sheets(pdir, timeline, tiles, out_dir, prefix='sheet'):
    """Contact sheets: each picture with its number, beat, time and line, and the words said there under it."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .polish import font_for
    tall = int(timeline['height']) > int(timeline['width'])
    cols, rows = (V_COLS, V_ROWS) if tall else (COLS, ROWS)
    tw, th = (TH, TW) if tall else (TW, TH)
    per = cols * rows
    for old in Path(out_dir).glob(f'{prefix}-*.jpg'):
        old.unlink()
    tdir = cdir(pdir) / 'tiles'
    head_font = font_for('#100 B100 0:00.0 L100', 14)
    names = {}
    for s0 in range(0, len(tiles), per):
        sheet = Image.new('RGB', (cols * tw, rows * (th + LABEL_H)), (16, 16, 20))
        dr = ImageDraw.Draw(sheet)
        name = f'{prefix}-{s0 // per + 1:02d}.jpg'
        for k, tl in enumerate(tiles[s0:s0 + per]):
            x, y = (k % cols) * tw, (k // cols) * (th + LABEL_H)
            sheet.paste(Image.open(tdir / tl['file']).convert('RGB').resize((tw, th)), (x, y))
            head = f"#{tl['n']}  B{tl['beat']}  {fmt_ts(tl['t'])}" + (f"  {tl['line']}" if tl.get('line') else '') + \
                (f"  {tl['mark']}" if tl.get('mark') else '') + ('  strip' if tl.get('strip') else '')
            dr.text((x + 4, y + th + 2), head, fill=(140, 220, 255) if tl.get('strip') else (255, 230, 120), font=head_font)
            said = tl.get('said') or '(no words)'
            small = font_for(said, 12)
            rows_txt, cur = [], ''
            for w in said.split():
                if cur and dr.textlength(cur + ' ' + w, font=small) > tw - 8:
                    rows_txt.append(cur)
                    cur = w
                else:
                    cur = (cur + ' ' + w).strip()
            rows_txt.append(cur)
            if len(rows_txt) > 2:
                rows_txt = rows_txt[:2]
                rows_txt[1] = rows_txt[1][:max(0, len(rows_txt[1]) - 1)] + '…'
            for j, txt in enumerate(rows_txt):
                textdraw.text(sheet, (x + 4, y + th + 19 + 14 * j), txt, small, (235, 235, 235))
            names.setdefault(name, []).append(tl['n'])
        sheet.save(Path(out_dir) / name, quality=82)
    return names


# ---------------------------------------------------------------- the facts code can measure

def _his_box(img, timeline):
    """What nothing may cover: his face; EK-028: in a gaming video the webcam's box, and no face the game shows."""
    if not timeline.get('gaming'):
        return _face_box(img)
    cam, k = timeline['gaming'].get('webcam'), img.width / timeline['width']
    return (cam['x'] * k, cam['y'] * k, (cam['x'] + cam['w']) * k, (cam['y'] + cam['h']) * k) if cam else None


def _face_box(img):
    """His face's box (x0, y0, x1, y1) in pixels in a Pillow picture, or None."""
    import cv2
    import numpy as np
    from . import vision
    bgr = cv2.cvtColor(np.asarray(img.convert('RGB')), cv2.COLOR_RGB2BGR)
    fs = vision.faces(bgr, min_h=0.05)
    if not fs:
        return None
    x, y, w, h = (float(v) for v in fs[0][3][:4])
    return x, y, x + w, y + h


def _ink_box(path):
    """(x0, y0, x1, y1, width, height) of what a see-through overlay draws, or None."""
    from PIL import Image
    try:
        im = Image.open(path)
    except OSError:
        return None
    if im.mode != 'RGBA':
        im = im.convert('RGBA')
    bb = im.getchannel('A').getbbox()
    return (*bb, im.width, im.height) if bb else None


def measure(pdir, timeline, tiles, quiet=False):
    """[fact]: what code can tell for sure, each with its kind (KINDS), times, ids and a suggested fix."""
    from . import broll
    from .reader import line_marks
    from .storyboard import _grab, still
    fps = rate(timeline['fps'])
    total = float(timeline['duration'])
    tr = gameviews.broll_tracks(timeline)
    words, rows, _ = _said_index(pdir, timeline)
    lm = line_marks(pdir)
    full = full_spans(timeline)
    allv2 = [_span(it, fps) for it in tr.get('V2') or []]
    facts = []

    def add(kind, t0, t1, what, fix, ids=()):
        facts.append({'id': f'F{len(facts) + 1}', 'kind': kind, 'how_bad': KINDS[kind][0], 't0': round(t0, 2),
                      't1': round(t1, 2), 'what': what, 'fix': fix, 'ids': [i for i in ids if i]})

    def plans_in(a, b, only_full=False):
        return [it.get('plan') for it in tr.get('V2') or [] if (not only_full or it.get('layout', 'full') == 'full')
                and _span(it, fps)[0] < b and _span(it, fps)[1] > a]

    # his face: long runs of clips, a minute mostly clips, the whole video (as broll.face_first measures). EK-019: no
    # fault by itself any more ("There is no strict rule for that"), unless settings "face_share_rule" is true
    rule = share_rule()
    runs, cur = [], None
    for a, b in full if rule else []:
        if cur and a - cur[1] < 0.8:
            cur[1] = max(cur[1], b)
        else:
            if cur:
                runs.append(cur)
            cur = [a, b]
    if cur:
        runs.append(cur)
    for a, b in runs:
        if b - a > broll.CLIP_RUN_MAX:
            add('face_gone', a, b, f'his face is gone for {b - a:.0f} s ({fmt_ts(a)}-{fmt_ts(b)}): clips one after another',
                'bring his face back between the clips: shorten one, or make one a small picture beside him',
                plans_in(a, b, True))
    win = broll.FACE_WINDOW_S
    busy = []
    for k in range(int(max(0.0, total - win) / 5) + 1 if rule else 0):
        a = k * 5.0
        if total - a >= win / 2 and cover(full, a, a + win) > broll.CLIPS_MAX * min(win, total - a):
            if busy and a <= busy[-1][1]:
                busy[-1][1] = min(total, a + win)
            else:
                busy.append([a, min(total, a + win)])
    for a, b in busy:
        add('face_gone', a, b, f'clips cover {cover(full, a, b) / (b - a):.0%} of {fmt_ts(a)}-{fmt_ts(b)} (his face '
            f'should be the main picture: at most about {broll.CLIPS_MAX:.0%} clips in any minute)',
            'turn one or two of these clips into small pictures beside him, or shorten them', [])
    share = 1 - cover(full, 0.0, total) / total if total else 1.0
    if rule and share < broll.FACE_MIN:
        add('face_gone', 0.0, total, f'his face is on screen {share:.0%} of the video (at least about '
            f'{broll.FACE_MIN:.0%})', 'fewer or shorter full-screen clips; small pictures beside him on jokes', [])
    # purple cards and empty GIF slots
    for t0, t1, kind, what, fix, ids in voiceonly.critic_facts(timeline) + oldsources.critic_facts(pdir, timeline):       # EK-032
        add(kind, t0, t1, what, fix, ids)
    for mk in timeline['markers'] if not voiceonly.on(timeline) else []:
        if mk.get('by') == 'broll' and mk['color'] in ('purple', 'blue'):
            a = float(mk['at'])
            add('card_left', a, a + float(mk.get('dur') or 2.0),
                f"{'a purple card (a picture still missing)' if mk['color'] == 'purple' else 'an empty GIF slot'} "
                f"{mk.get('id')} at {fmt_ts(a)}", 'find a picture for it, put his file in mine/, or drop it',
                [mk.get('id')])
    # the lines: a joke covered, a described scene with too little picture
    for r in rows:
        n, a, b = r[0]['n'], r[2], r[3]
        mark = (lm.get(n) or (None,))[0]
        if b - a <= 0.2 or not mark:
            continue
        if mark in ('punchline', 'sarcasm', 'sincere') and not voiceonly.on(timeline):
            c = cover(full, a, b)
            if c > COVER_SHARE * (b - a):
                add('face_on_punchline', a, b, f'L{n} is a {mark} ({fmt_ts(a)}-{fmt_ts(b)}) and a full-screen clip '
                    f'covers his face for {c:.1f} of its {b - a:.1f} s', 'the clip only after the line, or no clip there',
                    plans_in(a, b, True))
        if mark in ('scene', 'explanation') and b - a >= EXPLAIN_MIN_S:
            c = cover(allv2, a, b)
            if c < SHORT_SHARE * (b - a):
                add('clip_too_short', a, b, f'L{n} is a {mark} of {b - a:.1f} s ({fmt_ts(a)}-{fmt_ts(b)}) and pictures '
                    + (f'cover only {c:.1f} s of it' if c > 0.05 else 'cover none of it'),
                    'a clip as long as the line (the plan item\'s "until"), or two clips one after the other',
                    plans_in(a, b))
    # the same stretch of a source twice
    seen = []
    for it in sorted(tr.get('V2') or [], key=lambda x: x['rec_f']):
        m = timeline['media'][it['media']]
        pic = bool(it.get('still')) or m.get('kind') == 'still'
        key = m.get('path') if pic or not m.get('asset') else m['asset']
        off = float(m.get('offset') or 0)
        s0, s1 = (0.0, 1.0) if pic else (off + it['src_in'], off + it['src_out'])
        a, b = _span(it, fps)
        for k2, x0, x1, a0, pid in seen:
            if k2 == key and min(s1, x1) - max(s0, x0) > (0.0 if pic else 0.3):
                add('repeat', a, b, f"{it.get('plan')} at {fmt_ts(a)} shows the same {'picture' if pic else 'stretch'} "
                    f"as {pid} at {fmt_ts(a0)}", 'another moment of the source, or another clip', [it.get('plan'), pid])
                break
        seen.append((key, s0, s1, a, it.get('plan')))
    from . import lowquality                             # EK-018: a clip the library calls low quality
    for it, why, given in lowquality.placed(timeline):
        a, b = _span(it, fps)
        add('low_quality', a, b, f"a low-quality clip at {fmt_ts(a)}: {it.get('plan')} ({why})" +
            ('; from his own link' if given else ''),
            'his own link: keep it, unless the same moment is found in better quality' if given else
            f"the same moment in better quality: broll --again {it.get('plan')}; keep this one only if nothing better is found",
            [it.get('plan')])
    # a film's title without its clip
    pol = load_json(Path(pdir) / 'polish.json', {}) or {}
    kind_of = {x.get('id'): x.get('kind') for x in pol.get('text') or []}
    for it in tr.get('V3') or []:
        a, b = _span(it, fps)
        if kind_of.get(it.get('id')) == 'film_title' and b > a and cover(allv2, a, b) < 0.5 * (b - a):
            add('title_without_clip', a, b, f'text {it.get("id")} "{it.get("text")}" (a film\'s title) shows at '
                f'{fmt_ts(a)} without that film\'s clip under it', 'show it only while its clip plays, or drop it',
                [it.get('id')])
    # text over his face, or cut off at the edge
    cache = {}
    for it in tr.get('V3') or []:
        a, b = _span(it, fps)
        ink = _ink_box(timeline['media'][it['media']]['path'])
        if not ink or b <= a:
            continue
        x0, y0, x1, y1, w0, h0 = ink
        if x0 <= EDGE_PX or y0 <= EDGE_PX or x1 >= w0 - EDGE_PX or y1 >= h0 - EDGE_PX:
            add('text_cut_off', a, b, f'text {it.get("id")} "{it.get("text")}" reaches the edge of the picture at '
                f'{fmt_ts(a)}: cut off', 'shorter text, or a smaller one', [it.get('id')])
        t = (a + b) / 2
        if cover(full, t - 0.05, t + 0.05) > 0:
            continue                                     # a full-screen clip there: his face isn't on screen
        base = still(pdir, timeline, t, cache, base_only=True)
        face = _his_box(base, timeline)
        if not face:
            continue
        sx, sy = base.width / w0, base.height / h0
        tx0, ty0, tx1, ty1 = x0 * sx, y0 * sy, x1 * sx, y1 * sy
        ov = max(0.0, min(tx1, face[2]) - max(tx0, face[0])) * max(0.0, min(ty1, face[3]) - max(ty0, face[1]))
        area = (face[2] - face[0]) * (face[3] - face[1])
        if area > 0 and ov / area >= TEXT_ON_FACE:
            add('text_over_face', a, b, f'text {it.get("id")} "{it.get("text")}" covers {ov / area:.0%} of his face at '
                f'{fmt_ts(t)}', 'move it away from his face (the other side, or lower), or make it smaller',
                [it.get('id')])
    # a small picture (beside him, in a corner, a ring photo) over his face: at its start, middle and end (a punch-in
    # moves his face under it)
    for it in tr.get('V2') or []:
        box = it.get('box') if it.get('layout') in ('side', 'corner', 'ring') else None
        if not box or box.get('band') or box.get('cover') or box.get('pile'):   # a wall (1.1.3) or a pile (2.1.0) of
            #                                                                    photos covers him on purpose
            continue
        a, b = _span(it, fps)
        for t in sorted({a + min(0.2, (b - a) / 2), (a + b) / 2, max(a, b - 0.2)}):
            if cover(full, t - 0.05, t + 0.05) > 0:
                continue
            base = still(pdir, timeline, t, cache, base_only=True)
            face = _his_box(base, timeline)
            if not face:
                continue
            bw, bh = base.width * box.get('w', box['scale']), base.height * box.get('h', box['scale'])
            x0, y0 = base.width * box['cx'] - bw / 2, base.height * box['cy'] - bh / 2
            ov = max(0.0, min(x0 + bw, face[2]) - max(x0, face[0])) * max(0.0, min(y0 + bh, face[3]) - max(y0, face[1]))
            area = (face[2] - face[0]) * (face[3] - face[1])
            if area > 0 and ov / area >= TEXT_ON_FACE:
                add('text_over_face', t, t, f"the small picture {it.get('plan')} covers {ov / area:.0%} of his face at "
                    f'{fmt_ts(t)}', 'move it further into the corner, make it smaller, or end it sooner', [it.get('plan')])
                break
    # nothing on screen; black or empty clips (their own frames, without the text over them): the first and last
    # frame of each clip, and its frame at every picture the critic sees
    for tl in tiles:
        if tl['screen'][:1] == ['NOTHING from his recording here'] and not any('full screen' in x for x in tl['screen']):
            add('black_or_empty', tl['t'], tl['t'], f"nothing on screen at {fmt_ts(tl['t'])} (#{tl['n']})",
                'check the cut there', tl.get('ids') or [])
    jobs = []
    for it in tr.get('V2') or []:
        m = timeline['media'][it['media']]
        a, b = _span(it, fps)
        if it.get('still') or m.get('kind') == 'still':
            jobs.append((it, m['path'], None, a, 'is'))
            continue
        inside = [tl['t'] for tl in tiles if a <= tl['t'] < b]
        jobs += [(it, m['path'], it['src_in'] + 0.04, a, 'starts on')] + \
            [(it, m['path'], it['src_in'] + (t - a), t, 'shows') for t in inside] + \
            [(it, m['path'], max(it['src_in'], it['src_out'] - 0.08), b, 'ends on')]

    def look(job):
        from PIL import Image
        if job[2] is None:
            try:
                img = Image.open(job[1])
            except OSError:
                return None
        else:
            img = _grab(job[1], job[2], 160)
        return blank(img) if img is not None else None
    with ThreadPoolExecutor(WORKERS) as ex:
        found = list(ex.map(look, jobs))
    flagged = set()
    for (it, _, _, t, side), what in zip(jobs, found):
        if what and id(it) not in flagged:
            flagged.add(id(it))
            add('black_or_empty', t, t, f"{it.get('plan')} {side} a{' black' if what == 'black' else 'n empty'} frame at "
                f"{fmt_ts(t)}", 'another stretch of that clip (a moment later or earlier), or drop it', [it.get('plan')])
    # 2.0.0 (the score): the cut, the sound and the pace, measured
    from .common import settings
    from .polish import SOUNDS_BUSY, SOUNDS_PER_MIN, SOUND_WINDOW_S, STILL_NOTE_S, busiest, change_times, still_stretches
    from .qa import cuts_inside_words
    for side, w, t in cuts_inside_words(pdir, timeline):
        add('cut_in_word', t, t, f'a piece {side} inside the word "{w["w"]}" at {fmt_ts(t)}: part of the word is cut',
            'cut at the pause before or after that word (cut.json), then cut, broll --place and polish --build', [])
    whole = {x.get('id') for x in pol.get('sfx') or [] if x.get('whole')}
    moments = {}
    for it in tr.get('A3') or []:
        sid = str(it.get('id') or '')
        if sid and sid not in whole:                     # a graphic's sounds are one moment (a button's two clicks)
            key = sid.rsplit('-s', 1)[0] if sid.startswith('G') else sid
            moments.setdefault(key, []).append(_sec(it['rec_f'], fps))
    times = sorted((min(v), k) for k, v in moments.items())
    n, a, b = busiest([t for t, _ in times], SOUND_WINDOW_S)
    if n > SOUNDS_BUSY:
        per_min = float(settings().get('sounds_per_min', SOUNDS_PER_MIN) or SOUNDS_PER_MIN)
        add('too_many_sounds', a, b, f'{n} sounds in one minute ({fmt_ts(a)}-{fmt_ts(b)}): busy (about {per_min:g} a '
            f'minute, at most {SOUNDS_BUSY} in any minute)', 'leave out the weakest there (a whoosh first); keep the '
            'sounds on what is seen', [k for t, k in times if a - 1e-6 <= t <= b + 1e-6])
    bed = next((it for it in tr.get('A2') or [] if it.get('kind') == 'music_bed'), None)
    if bed and bed.get('duck_db') is not None and float(bed['duck_db']) < DUCK_MIN_DB:
        add('music_too_loud', 0.0, total, f"the music is only {float(bed['duck_db']):.1f} dB lower while he speaks (at "
            f'least {DUCK_MIN_DB:g}): his words compete with it', 'a quieter or calmer track (polish.json "music"), '
            'then polish --build', [])
    most = float(settings().get('still_note_s', STILL_NOTE_S) or 0)
    if most > 0 and not timeline.get('gaming'):          # (a game moves by itself)
        for a, b in still_stretches(change_times(timeline), total, most):
            add('nothing_new', a, b, f'{b - a:.0f} s with nothing new on screen ({fmt_ts(a)}-{fmt_ts(b)}): no clip, '
                'pop-up, punch-in or graphic (jump cuts don\'t count)', 'a punch-in on its strongest line, a pop-up or '
                'a topic tag; fine when only his face should speak there', [])
    from .proofpages import critic_facts                # EK-025
    for t0, t1, iid, what, fix in critic_facts(pdir, timeline):
        add('proof_mismatch', t0, t1, what, fix, [iid])
    for kind, t0, t1, what, fix, ids in hears_cut(pdir, timeline, quiet):          # 2.1.0
        add(kind, t0, t1, what, fix, ids)
    return facts


# ---------------------------------------------------------------- 2.1.0: the critic hears the cut
HEARS_MAX = 10                  # fumble facts a critic gets (the first in time): its input stays short
OPENING_EVERY_S = 1.0           # the opening as it plays: a picture about every second, two sheets at most
JOINS_MAX = 5                   # joins a listening pass flagged, listed
KEPT_SHARE = 0.5                # a take (or a stumble) counts as kept when this share of its words is in the edit
INTENDED = ('intentional', 'on purpose', 'for emphasis', 'for effect', 'deliberate')


def _short(text, n=34):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= n else text[:n].rstrip() + '...'


def _kept_span(timeline, words, i0, i1):
    """(clean start, clean end, share kept) of words i0..i1: the kept ones' times."""
    from .broll import word_span
    spans = [word_span(timeline, words[k]) for k in range(i0, min(i1, len(words) - 1) + 1)]
    spans = [s for s in spans if s[0] is not None]
    n = i1 - i0 + 1
    if not spans or n <= 0:
        return None, None, 0.0
    return spans[0][0], spans[-1][1], len(spans) / n


def hears_cut(pdir, timeline, quiet=False):
    """[(kind, t0, t1, what, fix, ids)]: where the cut kept something that looks like a fumble (takes.json's groups
    BROKEN, SAID_AGAIN and FUMBLE: more than one take kept, or the stumble itself), and the joins a listening pass
    (qa --listen) flagged. Facts only, never why the decider chose: groups it called intentional or was unsure of are
    left out (they are yours to judge). Settings (or project.json) "critic_hears_cut": false leaves all this out."""
    from .common import settings
    from .timeline import words_in
    own = load_json(Path(pdir) / 'project.json', {}) or {}
    if not {**settings(), **{k: own[k] for k in ('critic_hears_cut',) if k in own}}.get('critic_hears_cut', True):
        return []
    out = []
    takes = load_json(Path(pdir) / 'takes.json', {}) or {}
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    decided = {d.get('group'): d for d in (load_json(Path(pdir) / 'cut.json', {}) or {}).get('decisions') or []}
    found = []
    for g in takes.get('groups') or [] if not gameviews.on(timeline) else []:     # (EK-028: live talk over a game keeps these)
        if g.get('kind') not in ('BROKEN', 'SAID_AGAIN', 'FUMBLE'):
            continue
        d = decided.get(g['id']) or {}
        said = ' '.join(str(d.get(k) or '') for k in ('reason', 'said_once_ok', 'edge_ok')).lower()
        if d.get('sure') is False or any(w in said for w in INTENDED):
            continue
        if g['kind'] == 'FUMBLE':
            x = (g.get('options') or {}).get('X') or {}
            if not x.get('words'):
                continue
            a, b, share = _kept_span(timeline, words, *words_in(words, x['range']))
            if share >= KEPT_SHARE:
                found.append((a, ('fumble_left', a, b, f"{g.get('what') or 'a stumble'} stays in ({_short(x.get('text'))})",
                                  f'remove {fmt_ts(a)}-{fmt_ts(b)} if it is clearly heard', [g['id']])))
            continue
        kept = []
        for label, t in (g.get('takes') or {}).items():
            a, b, share = _kept_span(timeline, words, *words_in(words, t['range']))
            if share >= KEPT_SHARE:
                kept.append((label, a, b, t))
        if len(kept) < 2:
            continue
        what = ('a sentence that stopped half-way and its new start are both in' if g['kind'] == 'BROKEN'
                else 'the same idea is said twice') + ': ' + ' / '.join(
                    f"{fmt_ts(a)} \"{_short(t.get('text'))}\"" for _, a, _, t in kept[:3])
        gone = ' and '.join(f'{fmt_ts(a)}-{fmt_ts(b)}' for _, a, b, _ in kept[:-1])
        found.append((kept[0][1], ('fumble_left', kept[0][1], kept[-1][2], what,
                                   f'remove {gone} unless he says it twice on purpose', [g['id']])))
    found.sort(key=lambda x: x[0])
    out += [f for _, f in found[:HEARS_MAX]]
    if len(found) > HEARS_MAX and not quiet:
        print(f'   critic: {len(found) - HEARS_MAX} more kept fumble(s) not listed (takes.json)')
    res = load_json(Path(pdir) / 'qa-listen.json', None) or {}
    f = Path(pdir) / ('clean.mp4' if res.get('heard_file', 'clean.mp4') == 'clean.mp4' else Path('check') / res['heard_file'])
    if res.get('flagged') and f.exists() and abs(res.get('clean_mtime', 0) - f.stat().st_mtime) <= 1e-3:
        from .finalcheck import flagged_now
        for j in flagged_now(pdir, timeline, res, words)[0][:JOINS_MAX]:      # (the joins of this very edit, not of the one that was heard)
            bits = ([f"\"{' '.join(j['missing'])}\" not heard"] if j.get('missing') else []) + \
                   ([f"\"{' '.join(j['stray'])}\" heard but not in the words"] if j.get('stray') else [])
            out.append(('join_heard', float(j['t']), float(j['t']), f"the join at {fmt_ts(j['t'])}: {'; '.join(bits)}",
                        'listen there; cut at the pause before or after the word if it is clipped', []))
    return out


def face_per_minute(timeline):
    total = float(timeline['duration'])
    full = full_spans(timeline)
    out = []
    for k in range(int(total // 60) + 1):
        a, b = k * 60.0, min(total, k * 60.0 + 60.0)
        if b - a >= 10:
            out.append(f'{fmt_ts(a)} {1 - cover(full, a, b) / (b - a):.0%}')
    return out


# ---------------------------------------------------------------- the critic's input

def head_lines(pdir, timeline, tiles, rnd):
    from .brief import marks_line, plan_lines
    from .common import direction_line, kind_line
    from . import lessons
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    out = [f'EDITKARO CRITIC: {Path(pdir).name}, round {rnd}' + (f' (only the pictures that changed since round '
           f'{rnd - 1}, with their neighbours)' if rnd > 1 else ''), kind_line(pdir), *lessons.lines(pdir, 'critic')]
    if project.get('wishes'):
        out.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{w}"' for w in project['wishes']))
    pl = plan_lines(pdir)
    if pl:
        out += pl
    elif direction_line(pdir):
        out.append(direction_line(pdir))
    film = film_of(project)
    if film.get('title'):
        out.append(f"FILM: {film['title']}" + (f" ({film['year']})" if film.get('year') else ''))
    out.append(marks_line())
    from . import standins
    from .proofpages import critic_lines                # EK-025: what is marked on each page, and what he says there
    out += critic_lines(pdir, timeline)
    from .maps import critic_lines as map_lines         # EK-032: what each map says, and its sources
    out += map_lines(pdir, timeline)
    if standins.line(timeline):                         # EK-017
        out.append(f'STAND-INS: {standins.line(timeline)}. Never call one of these soft or low quality: judge what it shows.')
    total = float(timeline['duration'])
    out.append(f"THE EDIT: {fmt_ts(total)}, {int(timeline['width'])}x{int(timeline['height'])}, {len(tiles)} pictures")
    co = timeline.get('cold_open')
    op = (load_json(Path(pdir) / 'cut.json', {}) or {}).get('opening') or {}
    if co:
        from .timeline import cold_open_parts
        hooks = []
        for p in cold_open_parts(co):
            inside = [tl['n'] for tl in tiles if p['t0'] - 0.05 <= tl['t'] <= p['t1']]
            hooks.append(f"{p['lines'][0]}-{p['lines'][1]} ({fmt_ts(p['t0'])}-{fmt_ts(p['t1'])}"
                         + (f', pictures #{inside[0]}-#{inside[-1]}' if inside else '') + ')')
        out.append(('OPENING: a cold open: ' if len(hooks) == 1 else
                    f'OPENING: a cold open of {len(hooks)} hook lines, one after another: ') + ', then '.join(hooks)
                   + (' plays first' if len(hooks) == 1 else ' play first') + ', then the video from picture #1 ('
                   + ('the passage also plays' if len(hooks) == 1 else 'each also plays') + ' again at its own place)')
    elif op.get('kind') == 'start_at':
        out.append(f"OPENING: the video starts at {op.get('line')} (the warm-up before it is cut)")
    else:
        out.append('OPENING: as recorded')
    out += gameviews.critic_lines(pdir, timeline) + twoviews.critic_lines(timeline)
    if voiceonly.on(timeline):                          # EK-032: only his voice: no face to count
        return out + [voiceonly.critic_line(timeline)]
    if gameviews.on(timeline):
        return out + rule_lines()
    out.append('HIS FACE ON SCREEN, EACH MINUTE (code' + ('' if share_rule() else '; a number, no rule: a long run of clips '
               'that fit his words is fine') + '): ' + ' | '.join(face_per_minute(timeline)))
    out += rule_lines()
    return out


def tile_row(tl):
    head = ('*' if tl.get('changed') else '') + f"#{tl['n']:<4} B{tl['beat']:<4} {fmt_ts(tl['t'])}" + (f"  {tl['line']}" if tl.get('line') else '') + \
        (f" {{{tl['mark']}}}" if tl.get('mark') else '') + (f"  [strip {tl['strip']}]" if tl.get('strip') else '') + \
        (f'  "{tl["said"]}"' if tl.get('said') else '  (no words)')
    return head + '\n      ' + ' | '.join(tl['screen'])


def fact_row(fc, tiles):
    near = [tl['n'] for tl in tiles if fc['t0'] - 0.3 <= tl['t'] <= fc['t1'] + 0.3][:8]
    where = f"{fmt_ts(fc['t0'])}" + (f"-{fmt_ts(fc['t1'])}" if fc['t1'] - fc['t0'] > 0.05 else '')
    return f"{fc['id']} [{fc['how_bad']} {fc['kind']}] {where}" + (f" (#{near[0]}-#{near[-1]})" if near else '') + \
        f": {fc['what']}. Suggested: {fc['fix']}"


def lines_rows(pdir, timeline, a=None, b=None):
    from .reader import line_marks
    words, rows, _ = _said_index(pdir, timeline)
    lm = line_marks(pdir)
    out = []
    for r in rows:
        if a is not None and (r[3] < a or r[2] > b):
            continue
        mark = (lm.get(r[0]['n']) or (None,))[0]
        out.append(f"L{r[0]['n']:<4} {fmt_ts(r[2])}-{fmt_ts(r[3])}" + (f"  {{{mark}}}" if mark else '') +
                   f'  "{" ".join(words[k]["w"] for k in r[1])}"')
    return out


def write_packet(pdir, timeline, rnd, tiles, show, facts, out_txt, write_to, sheets_prefix, a=None, b=None, note=None, opening=()):
    """One critic's input: the head, the facts, the sheets, the pictures with what is on screen, the lines."""
    names = write_sheets(pdir, timeline, show, out_txt.parent, sheets_prefix)
    if opening:
        names = {**write_sheets(pdir, timeline, opening, out_txt.parent, 'opening'), **names}
    body = head_lines(pdir, timeline, tiles, rnd)
    if note:
        body.append(note)
    body.append('FACTS FROM CODE (measured: true; answer each in "facts": agree, or why it is fine here):')
    body += [fact_row(fc, tiles) for fc in facts] or ['(none)']
    rel = f'output/{Path(pdir).name}/critic/r{rnd}' + ('/parts' if out_txt.parent.name == 'parts' else '')
    body.append(f'SHEETS ({rel}/; under each picture: #number, beat, clean time, line, mark, then the words '
                'said there): ' + '; '.join(f'{k}: #{v[0]}-#{v[-1]}' for k, v in names.items()))
    body += opening_rows(opening) if opening else []
    body += ['', 'PICTURES (clean time; "him" = his face on screen; what is on screen and heard, from the edit):']
    body += [tile_row(tl) for tl in show]
    body += ['', 'LINES (clean time; {mark}: the reader\'s)'] + lines_rows(pdir, timeline, a, b)
    out_txt.write_text('\n'.join(body) + f'\nWRITE: {write_to}\n', encoding='utf-8')
    return names


def viewers(pdir, rnd=1):
    """What the strangers who watched it said (EK-040), oldest first: kept as critic/viewer-<n>.json when round `rnd` is made (again) and
    its folder goes. One viewer a video is the rule: a check made again must not ask for a second one."""
    d = Path(pdir) / 'critic'
    num = lambda p, text: int(text) if text.isdigit() else 0
    old = sorted(d.glob('viewer-*.json'), key=lambda p: num(p, p.stem[7:]))
    now = sorted((p for p in d.glob('r*/viewer.json') if num(p, p.parent.name[1:]) >= rnd), key=lambda p: num(p, p.parent.name[1:]))
    return [x for x in (load_json(p) for p in old + now) if x is not None]


def make(pdir, rnd=1, quiet=False):
    """Round 1 (all pictures) or a later round (only those that changed): sheets, facts and the critic's input(s)."""
    timeline = load_json(Path(pdir) / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {Path(pdir).name})')
    from .firstboard import refuse_sketch
    refuse_sketch(timeline, pdir, 'critic')             # 2.1.0: the critic looks at the real clips only
    name = Path(pdir).name
    watched, known = viewers(pdir, rnd), strangers.saved(pdir, rnd)
    if rnd == 1:
        shutil.rmtree(Path(pdir) / 'critic', ignore_errors=True)
    strangers.put(pdir, known)
    for later in (Path(pdir) / 'critic').glob('r*'):     # a round made again: the rounds after it are gone
        if later.is_dir() and later.name[1:].isdigit() and int(later.name[1:]) > rnd:
            shutil.rmtree(later, ignore_errors=True)
    d = cdir(pdir, rnd)
    for old in list(d.glob('*.json')) + list(d.glob('*.txt')) + list(d.glob('*.jpg')):
        old.unlink()
    shutil.rmtree(d / 'parts', ignore_errors=True)
    for n, seen in enumerate(watched, 1):
        save_json(d.parent / f'viewer-{n}.json', seen)
    if rnd > 1:                                           # 2.0.0: the list as the round before left it (with the
        save_json(d / 'before.json', load_json(Path(pdir) / 'critic' / 'fixes.json', {}) or {})   # skips), for merge
    tiles = make_tiles(pdir, timeline)
    draw_tiles(pdir, timeline, tiles, quiet)
    facts = measure(pdir, timeline, tiles, quiet)
    total = float(timeline['duration'])
    show, note = tiles, None
    now, last = opening_sig(timeline), (load_json(cdir(pdir, rnd - 1) / 'tiles.json', {}) or {}) if rnd > 1 else {}
    opening = opening_tiles(pdir, timeline, tiles) if now and now != last.get('opening') else []       # (as the round before saw it: not again)
    if rnd > 1:
        before = {tl['sig'] for tl in last.get('tiles') or []}
        changed = [k for k, tl in enumerate(tiles) if tl['sig'] not in before]
        keep = sorted({j for k in changed for j in (k - 1, k, k + 1) if 0 <= j < len(tiles)})
        show = [tiles[j] for j in keep]
        for j in keep:
            tiles[j]['changed'] = j in changed
        facts = [fc for fc in facts if any(fc['t0'] - 0.3 <= tiles[k]['t'] <= fc['t1'] + 0.3 for k in changed)]
        if opening and not show:                          # (only the opening changed)
            show = [tl for tl in tiles if tl['n'] in {x['same'] for x in opening}]
        note = (f'CHANGED: {len(changed)} picture(s) changed since round {rnd - 1} (marked * in PICTURES); the others '
                'are their neighbours, for context: review the changed ones') + (', and the opening (#O1 ...)' if opening else '')
    save_json(d / 'tiles.json', {'built': timeline.get('built'), 'round': rnd, 'tiles': tiles, **({'opening': now} if now else {}), **({'opening_tiles': opening} if opening else {})})
    save_json(d / 'facts.json', {'facts': facts})
    packets = {}
    if rnd > 1 and not show:
        save_json(d / 'packets.json', {})
        finalize(pdir, quiet, why=f'nothing changed since round {rnd - 1}, so no new look')
        return 0
    if total <= PART_MIN * 60 * 1.3:
        out = d / 'critic-input.txt'
        write_packet(pdir, timeline, rnd, tiles, show, facts, out, f'output/{name}/critic/r{rnd}/review.json', 'sheet',
                     note=note, opening=opening)
        packets['review.json'] = {'tiles': [tl['n'] for tl in show], 'facts': [fc['id'] for fc in facts], **_named_there(opening)}
    else:
        (d / 'parts').mkdir()
        n_parts = int(-(-total // (PART_MIN * 60)))
        for k in range(n_parts):
            lo, hi = k * PART_MIN * 60 - 20, (k + 1) * PART_MIN * 60 + 20
            mine = [tl for tl in show if lo <= tl['t'] < hi]
            fs = [fc for fc in facts if lo <= fc['t0'] < hi]
            if not mine:
                continue
            out = d / 'parts' / f'critic-part-{k + 1:02d}.txt'
            write_packet(pdir, timeline, rnd, tiles, mine, fs, out,
                         f'output/{name}/critic/r{rnd}/parts/review-{k + 1:02d}.json', f'sheet-{k + 1:02d}', lo, hi,
                         note=(note or '') + f' PART {k + 1} of {n_parts}: {fmt_ts(max(0, lo))}-{fmt_ts(min(total, hi))} '
                         '(20 s over each edge, for context)', opening=opening if k == 0 else ())
            packets[f'parts/review-{k + 1:02d}.json'] = {'tiles': [tl['n'] for tl in mine], 'facts': [fc['id'] for fc in fs], **_named_there(opening if k == 0 else ())}
    save_json(d / 'packets.json', packets)
    asked, why_not = strangers_watch(pdir, timeline, d, tiles, opening)
    if not quiet:
        n_sheets = len(list(d.glob('sheet-*.jpg'))) + len(list((d / 'parts').glob('*.jpg'))) if (d / 'parts').exists() \
            else len(list(d.glob('sheet-*.jpg')))
        print(f'-> round {rnd}: {len(show)} picture(s) on {n_sheets} sheet(s) (about {n_sheets * 1.55:.0f}k tokens to '
              f'look at), {len(facts)} fact(s) from code')
        for fc in facts:
            print('   ' + fact_row(fc, tiles))
        what = d / 'critic-input.txt' if 'review.json' in packets else d / 'parts'
        print(f'-> the critic\'s input: {what} ({len(packets)} part(s))')
        print(f'next: one editkaro-critic helper per part (fresh, all at once), then  python run.py critic {name} --check')
        if asked:
            print('\n'.join([f'and the strangers (look {strangers.seen(pdir) + 1} of at most {looks(pdir)} in the whole edit; the polish skill, 2b); `--check` takes their answers too:', *strangers.start_line(asked)]))
        elif said := why_not or stranger_line(pdir, timeline, len(watched)):
            print(said)
    return len(packets)


def strangers_watch(pdir, timeline, folder, tiles, opening=()):
    """EK-053: a gaming video made to entertain: the strangers' inputs of this round, when a look is due: (the files, or [] and why not). ([], '') = another
    kind of video, or settings "fun_score": false."""
    if not strangers.counts(pdir, timeline):
        return [], ''
    most, seen, fun = looks(pdir), strangers.seen(pdir), funscore.of(pdir)
    if seen >= most:
        return [], 'no stranger watches it in this round: ' + (f'they watched it {seen} time(s), at most {most}' if most else modes.why(pdir, 'viewer_looks'))
    if fun and not fun['under']:
        return [], f"no stranger watches it in this round: fun {fun['total']:.1f}, at least {fun['min']:g}"
    return strangers.write(pdir, timeline, folder, tiles, opening or opening_tiles(pdir, timeline, tiles)), ''


def looks(pdir):
    """How often a stranger may watch this gaming video before he does (settings "viewer_looks", EK-048): 0, 1 or 2."""
    n = modes.value(pdir, 'viewer_looks')
    return max(0, min(2, n)) if isinstance(n, int) and not isinstance(n, bool) else 2


def stranger_line(pdir, timeline, seen):
    """Whether the editkaro-viewer helper is due, for a gaming video made to entertain; '' for every other video."""
    from . import fun
    if not (timeline.get('gaming') and fun.entertaining(pdir)):
        return ''
    most = looks(pdir)
    if seen >= most:
        return f'no editkaro-viewer helper: ' + (f'a stranger watched it {seen} time(s), at most {most}' if most else modes.why(pdir, 'viewer_looks'))
    return f'and one editkaro-viewer helper (a stranger; look {seen + 1} of at most {most} in the whole edit; the polish skill, 2b)'


# ---------------------------------------------------------------- 2.0.0: the score and the rounds

def rounds_cfg(pdir=None):
    """(min_score, max_fix_rounds) from the settings; project.json's own (this video only) come first. The rounds follow the video's
    mode (EK-048); the score to reach is the same in every mode."""
    from .common import settings
    cfg = settings()
    if pdir is not None:
        own = load_json(Path(pdir) / 'project.json', {}) or {}
        cfg = {**cfg, **{k: own[k] for k in ('min_score',) if k in own}, 'max_fix_rounds': modes.value(pdir, 'max_fix_rounds', cfg, own)}
    try:
        least = float(cfg.get('min_score', MIN_SCORE))
    except (TypeError, ValueError):
        least = MIN_SCORE
    try:
        most = int(cfg.get('max_fix_rounds', MAX_FIX_ROUNDS))
    except (TypeError, ValueError):
        most = MAX_FIX_ROUNDS
    return min(10.0, max(0.0, least)), max(0, most)


def confirmed(it):
    """A must that stands: code measured it, or two critics saw it."""
    by = it.get('by') or []
    return it.get('how_bad') == 'must' and ('code' in by or 'second' in by or len(set(by)) > 1)


def cost(it):
    """The points one open problem costs its area (before a long video's scale)."""
    if any(str(it.get('note') or '').startswith(n) for n in FREE_NOTES):
        return 0.0                                    # skipped (the plan or his words), or the critic: fine here
    bad = it.get('how_bad')
    if bad == 'must' and not confirmed(it):
        return COST['should'] * UNSURE                # one critic saw it, nobody backed it
    return COST.get(bad, 0.0) * (UNSURE if it.get('sure') is False else 1.0)


def _tenth(x):
    """Rounded down to a tenth (honest: 9.47 is 9.4, not 9.5)."""
    return math.floor(round(x * 10, 6)) / 10


def score(items, seconds):
    """The problems still open, added up: {'total', 'areas': {area: points out of 10}, 'must_left', 'scale'}."""
    scale = min(1.0, PER_S / seconds) if seconds and seconds > 0 else 1.0
    off = {a: 0.0 for a in AREAS}
    must_left = 0
    for it in items:
        c = cost(it)
        off[AREA_OF.get(it.get('kind'), 'story')] += c * scale
        must_left += bool(c and confirmed(it))
    raw = {a: max(0.0, 10.0 - v) for a, v in off.items()}
    total = _tenth(sum(raw.values()) / len(raw))
    return {'total': min(total, MUST_CAP) if must_left else total, 'areas': {a: _tenth(v) for a, v in raw.items()},
            'must_left': must_left, 'scale': round(scale, 3)}


def score_line(sc, rules='his rules'):
    """"9.2 / 10 (the cut 10, the sound 9, ...)"."""
    parts = [f"{rules if a == 'rules' else AREAS[a][0]} {sc['areas'].get(a, 10.0):g}" for a in AREAS]
    return f"{sc['total']:.1f} / 10 ({', '.join(parts)})" + \
        (f'; a must left keeps it at most {MUST_CAP:.1f}' if sc.get('must_left') else '')


def settle(doc, seconds, rnd, last, least):
    """Scores fixes.json's doc and decides whether the rounds are over: no more to fix, the score reached (and no must
    left), or the last round. What is still open then goes to his list. -> the doc."""
    fix, pend, mine = list(doc.get('fix') or []), list(doc.get('pending') or []), list(doc.get('for_you') or [])
    sc = score(fix + pend + mine, seconds)
    reached = sc['total'] >= least - 1e-9 and not sc['must_left']
    final = not (pend and not last) and (not (fix or pend) or reached or last)
    final = final and (last or not more_fun(doc))         # EK-053: clean is not enough in a video made to entertain
    if final and (fix or pend):
        for f in fix:
            n = f.get('note')
            if reached:
                f['note'] = (f'{n}; ' if n else '') + f"left: the edit already scores {sc['total']:.1f}"
            elif rnd == 1:
                f['note'] = n or 'not fixed (settings "max_fix_rounds": 0)'
            else:
                f['note'] = {'not changed yet': 'not fixed'}.get(n, n) or 'found in the last round'
        for f in pend:
            f['note'] = 'one critic saw it, not checked twice'
        mine += fix + pend
        fix, pend = [], []
    doc.update({'fix': fix, 'pending': pend, 'for_you': mine, 'final': final,
                'score': {**sc, 'min': least, 'round': rnd, 'last': bool(last)}})
    doc['scores'] = [h for h in doc.get('scores') or [] if h.get('round', 0) < rnd] + [{'round': rnd, 'total': sc['total']}]
    return doc


def more_fun(doc):
    """EK-053: is the fun mark of the last look under the bar, and may the strangers look once more?"""
    fun = doc.get('fun')
    return bool(fun and fun['under'] and fun['again'])


def _seconds(pdir):
    return float((load_json(Path(pdir) / 'timeline.json', {}) or {}).get('duration') or 0.0)


def owner_score(pdir):
    """The critic's last score for the storyboard and posting: {'line', 'total', 'min', 'under', 'round', 'final'}, or
    None (no critic yet, or a review from before 2.0.0)."""
    doc = load_json(Path(pdir) / 'critic' / 'fixes.json', {}) or {}
    sc = doc.get('score')
    if not sc:
        return None
    least = float(sc.get('min', MIN_SCORE))
    return {'line': score_line(sc, rules='your rules'), 'total': sc['total'], 'min': least,
            'under': sc['total'] < least - 1e-9, 'round': doc.get('round'), 'final': bool(doc.get('final')), 'fun': funscore.of(pdir)}


def score_warning(pdir):
    """posting: one line when the critic's score was under the bar (a warning, never a stop), or None."""
    s = owner_score(pdir)
    if s and s['fun'] and s['fun']['under']:              # EK-053
        return (f"{funscore.both(s['fun'], s['total'])} of 10, under the {s['min']:g} EditKaro aims for (the weakest places were in its report): if you like it as it is, "
                'post away; this never stops posting')
    if not s or not s['under']:
        return None
    return (f"the critic scored EditKaro's edit {s['total']:.1f} / 10, under {s['min']:g} (its list was on the "
            "storyboard): if you fixed those in Resolve, post away; this never stops posting")


# ---------------------------------------------------------------- the critic's reviews: check and merge

def current_round(pdir):
    rs = sorted(int(p.name[1:]) for p in (Path(pdir) / 'critic').glob('r*') if p.is_dir() and p.name[1:].isdigit())
    return rs[-1] if rs else 0


def _check_review(doc, packet, kind_label):
    """[problem text] for one review file against what its critic was shown."""
    from .brief import JARGON
    probs = []
    if not isinstance(doc, dict):
        return [f'{kind_label}: not a JSON object']
    tiles = set(packet.get('tiles') or []) | set((packet.get('opening') or {}).values())
    facts = set(packet.get('facts') or [])
    for x in doc.get('problems') or []:
        k = x.get('kind')
        if k not in KINDS:
            probs.append(f"{kind_label}: problem kind {k!r} is not one of: {', '.join(KINDS)}")
        if x.get('tile') not in tiles:
            probs.append(f"{kind_label}: picture #{x.get('tile')} was not in its sheets")
        for f in ('what', 'fix'):
            v = str(x.get(f) or '')
            if f == 'what' and not v.strip():
                probs.append(f"{kind_label}: #{x.get('tile')} {k}: say what is wrong (\"what\")")
            if f == 'fix' and not v.strip() and KINDS.get(k, ('could',))[0] != 'could':
                probs.append(f"{kind_label}: #{x.get('tile')} {k}: suggest a fix (\"fix\")")
            if len(v) > LIMITS[f]:
                probs.append(f"{kind_label}: #{x.get('tile')} {f} is {len(v)} letters (at most {LIMITS[f]})")
            for j in JARGON:
                if j in v.lower():
                    probs.append(f"{kind_label}: #{x.get('tile')} {f}: say \"{j}\" in plain words (he is a creator, not an editor)")
    for a in doc.get('facts') or []:
        if a.get('id') not in facts:
            probs.append(f"{kind_label}: fact {a.get('id')} was not in its input")
        elif not a.get('agree', True) and not str(a.get('why') or '').strip():
            probs.append(f"{kind_label}: fact {a.get('id')}: say why it is fine (\"why\")")
    if len(str(doc.get('seen') or '')) > LIMITS['seen']:
        probs.append(f"{kind_label}: \"seen\" is {len(str(doc.get('seen')))} letters (at most {LIMITS['seen']})")
    return probs


def his_pictures(pdir, timeline):
    """2.1.0 (the owner, 2026-12-14: "I tried my best, I find this ... exclude this out of your rating"): the plan ids
    he filled himself (his files in mine/) and those he looked for and found nothing ("none_found" in plan.json)."""
    out = {v.get('plan') for v in (timeline.get('tracks') or {}).get('V2') or []
           if str(((timeline.get('media') or {}).get(v.get('media')) or {}).get('asset') or '').startswith('yours:')}
    plan = load_json(Path(pdir) / 'plan.json', {}) or {}
    out |= {it.get('id') for it in plan.get('items') or [] if it.get('none_found')}
    return {x for x in out if x}


def _item(kind, t, tiles_near, what, fix, by, ids=(), sure=True, t1=None, beat=None):
    return {'kind': kind, 'how_bad': KINDS[kind][0], 't': round(t, 2), 't1': round(t1 if t1 is not None else t, 2),
            'at': fmt_ts(t), 'beat': beat, 'tiles': [tl['n'] for tl in tiles_near],
            'sigs': sorted({tl['sig'] for tl in tiles_near}), 'ids': list(dict.fromkeys(i for i in ids if i)),
            'what': what, 'fix': fix, 'by': list(by), 'sure': bool(sure)}


def _same(a, b):
    return a == b or (SAME.get(a) is not None and SAME.get(a) == SAME.get(b))


def _near(tiles, t0, t1):
    return [tl for tl in tiles if t0 - 0.3 <= tl['t'] <= t1 + 0.3][:8] or \
        sorted(tiles, key=lambda tl: abs(tl['t'] - t0))[:1]


def merge(pdir, quiet=False):
    """Checks the round's review(s) and writes critic/fixes.json. -> the number of problems with the reviews."""
    rnd = current_round(pdir)
    if not rnd:
        die(f'no critic round yet: python run.py critic {Path(pdir).name}')
    d = cdir(pdir, rnd)
    timeline = load_json(Path(pdir) / 'timeline.json', {}) or {}
    least, most = rounds_cfg(pdir)
    last = rnd >= 1 + most                                # 2.0.0: round 1, then at most "max_fix_rounds" more
    packets = load_json(d / 'packets.json', {}) or {}
    drawn = load_json(d / 'tiles.json', {}) or {}
    tiles = drawn.get('tiles') or []
    by_n = {tl['n']: tl for tl in tiles}
    facts = (load_json(d / 'facts.json', {}) or {}).get('facts') or []
    probs, reviews = [], []
    for rel, packet in packets.items():
        doc = load_json(d / rel, None)
        if doc is None:
            probs.append(f'{rel}: missing (the critic writes it)')
            continue
        probs += _check_review(in_the_opening(doc, packet), packet, rel)
        reviews.append((rel, doc))
    second, looked = load_json(d / 'second.json', None), load_json(d / 'second-packet.json', {}) or {}
    if not share_rule():                                  # EK-019: how long his face is away is no fault by itself
        for doc in [doc for _, doc in reviews] + [second]:
            if isinstance(doc, dict):
                doc['problems'] = [x for x in doc.get('problems') or [] if x.get('kind') != 'face_gone']
    if second is not None:
        probs += _check_review(in_the_opening(second, looked), looked, 'second.json')
    probs += strangers.wrong(d)                            # EK-053: the strangers of this round
    if probs:
        for p in probs:
            print('PROBLEM', p)
        return len(probs)
    answers = {}
    for _, doc in reviews:
        for a in doc.get('facts') or []:
            prev = answers.get(a['id'])
            if prev is None or a.get('agree', True):      # two parts disagree: "a problem" wins
                answers[a['id']] = a
    items, for_you, pending = [], [], []
    for fc in facts:
        near = _near(tiles, fc['t0'], fc['t1'])
        it = _item(fc['kind'], fc['t0'], near, fc['what'], fc['fix'], ['code'], fc['ids'], t1=fc['t1'],
                   beat=near[0]['beat'] if near else None)
        it['fact'] = fc['id']
        a = answers.get(fc['id'])
        if a is not None and not a.get('agree', True):
            it['note'] = f"the critic thinks it is fine here: {a.get('why')}"
            for_you.append(it)
        elif it['how_bad'] == 'could':
            for_you.append(it)
        else:
            items.append(it)
    second_probs = (second or {}).get('problems') or []
    for _, doc in reviews:
        for x in doc.get('problems') or []:
            tl = by_n[x['tile']]
            kind = x['kind']
            near, early = [tl], bool(x.get('of_opening'))      # (seen in the opening: another place than the same moment later)
            hit = next((i for i in items + for_you if 'fact' in i and not early and _same(i['kind'], kind) and
                        i['t'] - 1.0 <= tl['t'] <= i['t1'] + 1.0), None)
            if hit:                                       # code measured it too: one problem, both see it
                if 'critic' not in hit['by']:
                    hit['by'].append('critic')
                    hit['seen'] = x['what']
                continue
            dup = next((i for i in items + for_you + pending if _same(i['kind'], kind) and abs(i['t'] - tl['t']) <= 1.0 and bool(i.get('of_opening')) == early), None)
            if dup:
                continue
            it = _item(kind, tl['t'], near, ('In the opening: ' if early else '') + x['what'], x.get('fix') or '', ['critic'], tl.get('ids') or [],
                       x.get('sure', True), beat=tl['beat'])
            if early:
                it.update(of_opening=True, sigs=[drawn.get('opening')])      # (it changes when the opening does)
            if it['how_bad'] == 'could':
                for_you.append(it)
            elif it['how_bad'] == 'must' and last:        # 2.0.0: no second look in the last round: on his list,
                it['note'] = 'one critic saw it in the last round, not checked twice'   # costing half a should
                items.append(it)
            elif it['how_bad'] == 'must':
                agree = next((y for y in second_probs if _same(y.get('kind'), kind) and bool(y.get('of_opening')) == early and   # the same picture, or the
                              (y.get('tile') == tl['n'] or                                    # same clip or text on
                               set((by_n.get(y.get('tile')) or {}).get('ids') or []) & set(tl.get('ids') or []))), None)
                if agree:
                    it['by'].append('second')
                    items.append(it)
                elif second is not None and (looked.get('opening') if early else tl['n'] in (looked.get('tiles') or [])):
                    it['note'] = 'one critic saw it, a second look did not'
                    it['how_bad'] = 'should'
                    it['sure'] = False
                    for_you.append(it)
                else:
                    pending.append(it)
            else:
                items.append(it)
    fixes = Path(pdir) / 'critic' / 'fixes.json'
    old = (load_json(d / 'before.json', None) if rnd > 1 else None) or load_json(fixes, {}) or {}
    done = []
    if rnd > 1:                                           # what the round before asked for: fixed, still there, untouched
        now = {tl['sig'] for tl in tiles} | {drawn.get('opening')}
        carried = []
        waited = [f for f in old.get('pending') or []]        # (put right before anybody looked a second time: this round is the second look)
        for f in (old.get('fix') or []) + waited:
            changed = any(s not in now for s in f.get('sigs') or []) or not f.get('sigs')
            again = next((i for i in items + for_you + pending if _same(i['kind'], f['kind']) and
                          abs(i['t'] - f['t']) <= 1.5 and bool(i.get('of_opening')) == bool(f.get('of_opening'))), None)
            if changed and not again:
                done.append({**f, 'status': 'fixed', 'round': rnd})
            elif again:                                   # one problem: what is seen now, with its story
                if f in waited and again['how_bad'] == 'must' and not confirmed(again):      # (two critics saw it: the one before, and this one)
                    f = {**f, 'by': [*f['by'], 'second']}
                if confirmed(f) and again['how_bad'] == 'must' and not confirmed(again):
                    again['by'] = list(dict.fromkeys(again['by'] + f['by']))   # two critics saw it before: it
                    if str(again.get('note') or '').startswith('one critic saw it'):   # stands, no new second look
                        again.pop('note')
                    if again in pending:
                        pending.remove(again)
                        items.append(again)
                again.setdefault('note', 'still there after the fix' if changed else 'not changed yet')
            elif f in waited:                             # (still one critic's word)
                pending.append(f)
            else:                                         # its pictures didn't change: nobody touched it
                carried.append({**f, 'note': 'not changed yet'})
        items = carried + items
        mine = old.get('for_you') or []                   # already on his list: not again
        seen_before = lambda i: any(_same(i['kind'], o['kind']) and abs(i['t'] - o['t']) <= 1.0 and bool(i.get('of_opening')) == bool(o.get('of_opening')) for o in mine)   # noqa: E731
        items, pending, for_you = ([i for i in grp if not seen_before(i)] for grp in (items, pending, for_you))
        for_you = mine + for_you
        done = (old.get('done') or []) + done
    yours = his_pictures(pdir, timeline)               # 2.1.0 (the owner): what he found himself is the best there is:
    if yours:                                           # on his list, never scored (no loop of fixes it can't pass)
        his = lambda i: bool(set(i.get('ids') or []) & yours)   # noqa: E731
        for i in items + pending + for_you:
            if his(i):
                i['note'] = YOURS_NOTE
        for_you += [i for i in items + pending if his(i)]
        items, pending = [i for i in items if not his(i)], [i for i in pending if not his(i)]
    for k, it in enumerate(items + pending + for_you, 1):
        it['id'] = f'X{k}'
    out = {'version': 1, 'round': rnd, 'final': False,
           'made': datetime.datetime.now().isoformat(timespec='seconds'), 'built': timeline.get('built'),
           'seen': [str(doc.get('seen') or '') for _, doc in reviews if doc.get('seen')],
           'good': [str(g) for _, doc in reviews for g in doc.get('good') or []][:12],
           'fix': items, 'pending': pending, 'for_you': for_you, 'done': done, 'skipped': old.get('skipped') or [],
           'scores': old.get('scores') or []}
    if rnd > 1:
        out['seen'] = (old.get('seen') or []) + out['seen']
        out['good'] = (old.get('good') or []) + out['good']
    strangers.take(pdir, d, rnd)
    if fun := funscore.of(pdir):                          # EK-053: the second mark of a video made to entertain
        out['fun'] = fun
    settle(out, float(timeline.get('duration') or 0.0), rnd, last, least)
    for it in out['fix'] + out['pending'] + out['for_you']:                  # (where it is in his recording: a later cut moves it)
        if 'rec' not in it and (rec := _recorded_at(timeline, it['t'])) is not None:
            it['rec'] = rec
    save_json(fixes, out)
    from . import findings                                # 2.1.0: the round's findings kept (vision 011)
    findings.collect_safe(pdir)
    if not quiet:
        report(pdir, out)
    return 0


def finalize(pdir, quiet=False, why='nothing changed since the round before'):
    """The rounds end now (nothing changed since the round before, the last one, or --stop): every fix still asked for goes
    to the owner's list, with the honest score."""
    p = Path(pdir) / 'critic' / 'fixes.json'
    doc = load_json(p, {}) or {}
    for f in doc.get('fix') or []:
        f['note'] = {'not changed yet': 'not fixed', None: 'not fixed'}.get(f.get('note'), f.get('note'))
    least, _ = rounds_cfg(pdir)
    settle(doc, _seconds(pdir), doc.get('round') or current_round(pdir) or 1, True, least)
    doc['stopped'] = why
    save_json(p, doc)
    if not quiet:
        print(f'-> the rounds are over: {why}.')
        report(pdir, doc)


def skip(pdir, xid, why):
    p = Path(pdir) / 'critic' / 'fixes.json'
    doc = load_json(p, {}) or {}
    it = next((f for f in doc.get('fix') or [] if f.get('id') == xid), None)
    if not it:
        die(f'no fix {xid} waiting (python run.py critic {Path(pdir).name} --status)')
    doc['fix'] = [f for f in doc['fix'] if f is not it]
    it['note'] = f'not changed: {why}'
    doc['for_you'] = (doc.get('for_you') or []) + [it]
    doc.setdefault('skipped', []).append(xid)
    least, most = rounds_cfg(pdir)                        # 2.0.0: a skip costs nothing: the score may be reached now
    rnd = doc.get('round') or 1
    settle(doc, _seconds(pdir), rnd, rnd >= 1 + most, least)
    save_json(p, doc)
    print(f'-> {xid} goes to his list: {why}')
    if doc.get('final'):
        print(f"-> score {score_line(doc['score'])}: the rounds are over; next: the storyboard "
              f'(python run.py storyboard {Path(pdir).name})')


def fixed(pdir, xid, why):
    """EK-030: a problem put right after the rounds were over (a good score ends them with the open ones on his list). It leaves
    "I'm not sure about these"; the storyboard says what was changed, and that no critic looked again. The score stays."""
    p = Path(pdir) / 'critic' / 'fixes.json'
    doc = load_json(p, {}) or {}
    for group in ('fix', 'pending', 'for_you'):
        it = next((f for f in doc.get(group) or [] if f.get('id') == xid), None)
        if it:
            break
    else:
        die(f'no {xid} there (python run.py critic {Path(pdir).name} --status)')
    if not doc.get('final'):
        die(f'the rounds are not over: python run.py critic {Path(pdir).name} --again looks at what you changed')
    doc[group] = [f for f in doc[group] if f is not it]
    doc.setdefault('after', []).append({**it, 'changed': why})
    save_json(p, doc)
    print(f'-> {xid} is off his list; the storyboard says: {why}')


def changed_since(pdir, points):
    """Those of these problems whose pictures are different now (1 Jan 2027): what waited for a second look was put right in the meantime. A second look would judge
    a picture that is gone; the next round sees the new one."""
    points = [f for f in points if f.get('sigs')]
    timeline = load_json(Path(pdir) / 'timeline.json') if points else None
    if not timeline:
        return []
    now = {opening_sig(timeline)}
    if any(not str(s).startswith('opening-') for f in points for s in f['sigs']):
        now |= {tl['sig'] for tl in make_tiles(pdir, timeline)}
    return [f for f in points if any(s not in now for s in f['sigs'])]


def second_look(pdir, quiet=False):
    """A fresh critic on the pictures around each serious problem only one critic saw (it is not told what)."""
    rnd = current_round(pdir)
    doc = load_json(Path(pdir) / 'critic' / 'fixes.json', {}) or {}
    pend = doc.get('pending') or []
    if not pend:
        print('-> nothing waits for a second look.')
        return 0
    moved = changed_since(pdir, pend)
    if moved:
        print(f"-> {', '.join(f['id'] for f in moved)}: changed since the critic saw it, so no second look: the next round (--again) sees it as it is now")
        pend = [f for f in pend if f not in moved]
        if not pend:
            print(f'next: python run.py critic {Path(pdir).name} --again')
            return 0
    d = cdir(pdir, rnd)
    timeline = load_json(Path(pdir) / 'timeline.json')
    drawn = load_json(d / 'tiles.json', {}) or {}
    tiles = drawn.get('tiles') or []
    opening = drawn.get('opening_tiles') or [] if any(it.get('of_opening') for it in pend) else []
    want = {n + j for it in pend for n in it['tiles'] for j in (-1, 0, 1)}
    show = [tl for tl in tiles if tl['n'] in want]
    out = d / 'second-input.txt'
    write_packet(pdir, timeline, rnd, tiles, show, [], out, f'output/{Path(pdir).name}/critic/r{rnd}/second.json',
                 'second-sheet', note='A SECOND LOOK: only these pictures, from a longer edit; review them as usual', opening=opening)
    save_json(d / 'second-packet.json', {'tiles': [tl['n'] for tl in show], 'facts': [], **_named_there(opening)})
    (d / 'second.json').unlink(missing_ok=True)
    if not quiet:
        print(f'-> a second look at {len(show)} picture(s): {out}')
        print(f'next: one fresh editkaro-critic helper on it, then  python run.py critic {Path(pdir).name} --check')
    return len(show)


def report(pdir, doc):
    fix, pend, mine = doc.get('fix') or [], doc.get('pending') or [], doc.get('for_you') or []
    n_must = sum(1 for f in fix if f['how_bad'] == 'must')
    least, most = rounds_cfg(pdir)
    rnd = doc.get('round') or 1
    fun = funscore.of(pdir)                               # EK-053: both marks first, each by its name
    if fun:
        print(f"-> {funscore.both(fun, (doc.get('score') or {}).get('total'))}  (both have to reach {least:g})")
    print(f"-> the critic, round {rnd} of at most {1 + most}: {len(fix)} to fix ({n_must} must, {len(fix) - n_must} "
          f"should), {len(pend)} waiting for a second look, {len(mine)} for the owner to look at"
          + (f", {len(doc.get('done') or [])} fixed" if doc.get('done') else ''))
    sc = doc.get('score')
    if sc:                                                # 2.0.0
        hist = ' -> '.join('%.1f' % h['total'] for h in doc.get('scores') or [])
        print(f"   SCORE {score_line(sc)}" + (f'  (round by round: {hist})' if '->' in hist else '')
              + ('  (before the second look)' if pend else ''))
    for title, group in (('TO FIX', fix), ('A SECOND LOOK FIRST', pend), ('FOR THE OWNER ("I\'m not sure about these")', mine)):
        if group:
            print(f'   {title}:')
            for f in group:
                print(f"   {f['id']:<4} {f['how_bad']:<6} B{f.get('beat')} {f['at']}  {f['what']}"
                      + (f"  -> {f['fix']}" if f.get('fix') else '') + (f"  ({f['note']})" if f.get('note') else '')
                      + (f"  [{', '.join(f['ids'])}]" if f.get('ids') else ''))
    name, more = Path(pdir).name, bool(fun) and more_fun({'fun': fun}) and not doc.get('final')
    if fun:
        print('\n'.join('   ' + ln for ln in funscore.report(pdir, strangers.last(pdir), fun)))
    if pend:
        print(f'next: python run.py critic {name} --second  (a fresh helper), then --check again'
              '\n      (changed already since the critic saw it: no second look, --again sees it as it is now)')
    elif fix:
        print(f"next: {'under ' + format(least, 'g') + ': ' if sc else ''}fix them (plan.json, the picks, polish.json; "
              f'then broll --place and polish --build), --skip what goes against the plan or his words, then  python '
              f'run.py critic {name} --again  (round {rnd + 1} of at most {1 + most})'
              + ('; what nobody laughed at goes too, or something better comes in its place' if fun and fun['to_go'] else ''))
    elif more:
        print(f"next: the edit is clean, and not funny enough yet (fun {fun['total']:.1f}, under {least:g}): take out what nobody laughed at, or put something better in its place (what they wanted stands "
              f'beside it), shorten where they waited; polish --build, then  python run.py critic {name} --again  (round {rnd + 1} of at most {1 + most}; fresh strangers)')
    else:
        if sc and sc['total'] < float(sc.get('min', least)) - 1e-9:
            print(f"-> the rounds are over at {sc['total']:.1f}, under {float(sc.get('min', least)):g}: tell him the "
                  'honest score and what needs him (his list, on the storyboard)')
        elif sc:
            print(f"-> {sc['total']:.1f}: at least {float(sc.get('min', least)):g}, the rounds are over")
        if fun and fun['under']:
            print(f"-> fun {fun['total']:.1f}, under {fun['min']:g}" + (': no stranger looks again in this edit' if not fun['again'] else '') + '. What most of them got nothing from may still go '
                  '(say so: the mark stays as they gave it). Tell him both marks and the three weakest places, as they are')
        print(f'next: the storyboard (python run.py storyboard {name}): it shows the score and his list')


CHANGED = "changed after the critic's last look: "


def _recorded_at(timeline, t):
    """A second of the edit -> the same moment in his recording, or None."""
    for it in ((timeline or {}).get('tracks') or {}).get('V1') or []:
        if it.get('rec_range') and it['rec_in'] - 1e-3 <= t <= it['rec_in'] + it['rec_range'][1] - it['rec_range'][0] + 1e-3:
            return round(it['rec_range'][0] + t - it['rec_in'], 3)
    return None


def owner_list(pdir):
    """What the storyboard shows him: [(seconds, text)] of the critic's last round, or []. The seconds are those of the edit as it is now:
    a cut after the critic's last look moves them (27 Dec 2026), and what was cut out is no problem any more."""
    from .broll import clean_at
    doc, timeline = load_json(Path(pdir) / 'critic' / 'fixes.json', {}) or {}, load_json(Path(pdir) / 'timeline.json', {}) or {}
    v1 = (timeline.get('tracks') or {}).get('V1') or []

    def now(f, gone=False):
        t = float(f.get('t') or 0.0)
        if f.get('rec') is None or not v1 or not all(it.get('rec_range') for it in v1):
            return t
        there = clean_at(timeline, float(f['rec']))
        if there is None and gone:                          # (cut out: where the edit goes on)
            there = min((it['rec_in'] for it in v1 if it['rec_range'][0] >= float(f['rec'])), default=float(timeline.get('duration') or t))
        return None if there is None else round(there, 2)
    out = [(now(f), f"{f['what']}" + (f" (suggested: {f['fix']})" if f.get('fix') else '') + (f" [{f['note']}]" if f.get('note') else ''))
           for f in (doc.get('for_you') or []) + (doc.get('fix') or []) + (doc.get('pending') or [])]
    out += [(now(f, True), CHANGED + f['changed']) for f in doc.get('after') or []]
    return sorted(x for x in out if x[0] is not None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--check', action='store_true', help="check the critic's review(s) and merge them")
    g.add_argument('--second', action='store_true', help='a second look where only one critic saw a serious problem')
    g.add_argument('--again', action='store_true', help='the next round: only the pictures that changed (2.0.0: while '
                   'the score is under "min_score", at most "max_fix_rounds" rounds of fixes)')
    g.add_argument('--stop', action='store_true', help='stop the rounds now: what is open goes to his list, with the score (--why: the reason, "he said: enough, show me")')
    g.add_argument('--skip', metavar='ID', help='a fix not made: it goes to his list (with --why)')
    g.add_argument('--fixed', metavar='ID', help='put right after the last round: off his list (--why: what is different now)')
    g.add_argument('--status', action='store_true', help='what is fixed, and what goes to him')
    ap.add_argument('--why', default='', help='with --skip and --stop: why; with --fixed: what is different now (plain words)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.check:
        raise SystemExit(1 if merge(pdir) else 0)
    if a.second:
        second_look(pdir)
        return
    if a.skip:
        if not a.why.strip():
            die('say why with --why "..." (it goes to his list)')
        skip(pdir, a.skip, a.why.strip())
        return
    if a.fixed:
        if not a.why.strip():
            die('say what is different now with --why "..." (the storyboard shows it)')
        fixed(pdir, a.fixed, a.why.strip())
        return
    if a.status:
        doc = load_json(Path(pdir) / 'critic' / 'fixes.json', None)
        if not doc:
            print('-> no critic review yet' + ('' if modes.value(pdir, 'critic') else f' ({modes.why(pdir, "critic")})'))
            return
        report(pdir, doc)
        return
    if a.again or a.stop:
        doc = load_json(Path(pdir) / 'critic' / 'fixes.json', None)
        if not doc:
            die(f'round 1 first: python run.py critic {pdir.name}, the helper, then --check')
        if doc.get('final'):
            print('-> the critic is done' + (f": score {doc['score']['total']:.1f}" if doc.get('score') else '')
                  + '; his list goes with the storyboard.')
            report(pdir, doc)
            return
        if a.stop:
            finalize(pdir, why=a.why.strip() or 'stopped before the last round')
            return
        if doc.get('pending'):
            # 28 Dec 2026: the second look shows the pictures of the round; when the edit was built again since, it would judge what is gone. 1 Jan 2027: what was
            # changed since goes into the next round with the other changed pictures (before: a whole new round, or --stop)
            moved = changed_since(pdir, doc['pending'])
            wait = [f['id'] for f in doc['pending'] if f not in moved]
            if wait:
                die(f"a second look waits first ({', '.join(wait)}: its pictures are as the critic saw them): python run.py critic {pdir.name} --second"
                    + (f"\n   ({', '.join(f['id'] for f in moved)} was changed since: --again looks at it after that)" if moved else ''))
            print(f"-> {', '.join(f['id'] for f in moved)}: changed since the critic saw it: this round looks at the new pictures")
        _, most = rounds_cfg(pdir)
        rnd = int(doc.get('round') or 1) + 1              # (a round started but not merged is made again)
        if rnd > 1 + most:
            finalize(pdir, why=f'that was the last round (settings "max_fix_rounds": {most})')
            return
        make(pdir, rnd=rnd)
        return
    if not modes.value(pdir, 'critic'):
        print(f'note: no critic in this video ({modes.why(pdir, "critic")}); making its input anyway (you asked for it).')
    make(pdir, rnd=1)


if __name__ == '__main__':
    main()
