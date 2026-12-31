"""Phase 3: B-roll. When you name something, the viewer sees it; where your face doesn't look good, something
fitting covers it; jokes get GIF slots; nothing is ever guessed.

    python run.py broll <project> --plan      face check + the planner's input (parts for long videos)
       (Claude: editkaro-broll-planner helpers -> plan.json, or broll/parts/plan-part-NN.json)
    python run.py broll <project> --check     check plan.json: anchors found and kept, fields, clashes
    python run.py broll <project> --sketch    2.1.0: no search: every planned picture as a purple card in its place
                                              (the storyboard before B-roll; firstboard.py)
    python run.py broll <project> --research  1.5.0: the researchers' inputs, one per few subjects (who and what)
       (Claude: editkaro-broll-researcher helpers -> broll/research/research-NN.json; then --research --check)
    python run.py broll <project>             search, find the moments, make contact sheets -> broll/finds.json
                                              (1.5.0: with the researchers' pools and the maps of their sources)
       (Claude: editkaro-asset-judge helpers -> broll/judge-NN.json, joined into picks.json)
    python run.py broll <project> --place     fetch the chosen pieces at full quality, lay them on V2, markers,
                                              todo.md, credits.md; then render and export as usual
    python run.py broll --library [--clean]   the asset library (python run.py library); remove expired / over the limit

Items are tied to words (a line and the words said), not seconds, so after a change to the clean cut
(`keep`, `remove`, `cut`) `broll <project> --place` puts everything back in place with no new search.
The full spec: docs/phase-3-broll.md. Sources and their terms: docs/assets-and-copyright.md.
"""
import argparse
import datetime
import json
import math
import re
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import modes
from .common import ROOT, card_for, die, film_of, fmt_ts, load_json, preferences_block, project_dir, rate, save_json, settings

PART_MIN = 20.0           # long videos: one planner part per this many minutes
TYPES = ('broll', 'insert', 'gif_slot', 'face_cover', 'keep_face', 'proof', 'map')      # (proof: EK-025, map: EK-032, code's own)
YOURS = 'mine'            # output/<project>/mine/: your own files ("P8.mp4" for a marker; "01-website.mp4" in order)
VIDEO_EXT = ('.mp4', '.mov', '.mkv', '.webm', '.m4v', '.gif')
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp')
SUBJECTS = ('reviewed_film', 'referenced_film', 'person', 'art', 'place', 'thing')
NAMED = ('reviewed_film', 'referenced_film', 'person')
NAMED_LINE = ('ONLY WHERE HE NAMES SOMEONE (the wish for this video; it comes before the style card and every amount): plan a clip only for a film, a '
              'show, a game, a person or a character he says by name (where he first says it, and where he describes a scene of it), and for what he '
              'asked for himself (his files, his links, INSTRUCTIONS). Nothing else: no mood pictures, no places or things, no GIF slots, no face '
              'covers. Everywhere else his face stays, and nothing is missing there.')
NAMED_DROP = 'B-roll only for what you name in this video'
VIDEO_KINDS = ('movie_clip', 'stock')   # items that want moving footage (the rest: pictures, cards)
DEFAULT_LAG = 0.4
MIN_BROLL = 1.0           # no B-roll shorter than this (unless its shot is shorter: a flash, below)
FLASH = 0.4               # 1.1.0: a trailer shot under 1 s, or a planned quick burst, goes in down to this (settings
                          # "broll_flash"; 0 = never shorter than MIN_BROLL, as before 1.1.0)
MIN_FACE_GLIMPSE = 0.8    # no glimpse of the face shorter than this between two B-rolls
JUMP_COVER = 0.5          # a cut on V1 this close to a B-roll's edge is covered by stretching the B-roll
MAX_SLIP = 0.6            # a B-roll may start this much late, right after the one before it
EPS = 1e-6                # 8.2 - 7.2 is 0.9999999999999991 in floating point
SHEET_ITEMS = 3           # items per judge sheet
QUICK_ITEMS = 12          # items per quick-check sheet
BATCH_SHEETS = 4          # sheets per judge helper


# ---------------------------------------------------------------- times

def kept_items(timeline):
    return [it for it in timeline['tracks']['V1']]


def clean_at(timeline, t_rec):
    """Recording second -> clean second, or None when that moment was cut out."""
    for it in timeline['tracks']['V1']:
        a, b = it['rec_range']
        if a - 1e-3 <= t_rec <= b + 1e-3:
            return it['rec_in'] + (t_rec - a)
    return None


def frame_span(t0, t1, fps):
    """(first frame, number of frames) of a stretch: its end counted from its own end time, so two clips that meet
    never overlap by the frame their two roundings disagreed on (0.10.1: P8 and P9 overlapped by one frame)."""
    from fractions import Fraction
    f0 = int(round(Fraction(t0).limit_denominator(100000) * fps))
    f1 = int(round(Fraction(t1).limit_denominator(100000) * fps))
    return f0, max(1, f1 - f0)


def word_kept(timeline, w):
    return clean_at(timeline, w['s'] + 0.01) is not None and clean_at(timeline, w['e'] - 0.01) is not None


def word_span(timeline, w):
    """A kept word's clean (start, end), or (None, None) when it was cut. Measured 10 ms inside the word, as
    word_kept is: a cut snapped to the frame grid can land a millisecond inside a kept word's edge (a removal that
    starts right where a word ends, at 60 fps), and the word's own edge then has no clean time."""
    d = min(0.01, max(0.0, (w['e'] - w['s']) / 2))
    a, b = clean_at(timeline, w['s'] + d), clean_at(timeline, w['e'] - d)
    if a is None or b is None:
        return None, None
    return max(0.0, a - d), b + d


SHOW_TYPES = ('show', 'note')                            # what the B-roll planner acts on; polish takes the rest


def spoken_instructions(pdir, timeline, words=None, lines=None):
    """The edit instructions you said while recording ("yahan website dikhana") that the cut took out, each with the
    kept lines around the place it was: [{'group', 'types', 'do', 'said', 'before', 'after', 'at'}] ('at' clean s).
    An instruction Claude judged to be for the viewer (X kept) is not one."""
    takes = load_json(pdir / 'takes.json', {}) or {}
    from .timeline import words_in
    cut = load_json(pdir / 'cut.json', {}) or {}
    words = words if words is not None else load_json(pdir / 'transcript' / 'words.json') or []
    lines = lines if lines is not None else load_json(pdir / 'transcript' / 'sentences.json') or []
    decided = {d.get('group'): d for d in cut.get('decisions') or []}
    out = []
    for g in takes.get('groups') or []:
        if g.get('kind') != 'INSTRUCTION':
            continue
        d = decided.get(g['id']) or {}
        rem = d.get('remove')
        rem = rem if isinstance(rem, list) else [rem] if rem else []
        x = g['options']['X']
        if 'X' not in rem and not d.get('instruction'):
            continue
        x0, x1 = words_in(words, x['range']) if x.get('range') else x['words']
        before = next((k for k in range(x0 - 1, -1, -1) if word_kept(timeline, words[k])), None)
        after = next((k for k in range(x1 + 1, len(words)) if word_kept(timeline, words[k])), None)
        line_of = lambda k: next((ln['n'] for ln in lines if ln['i0'] <= k <= ln['i1']), None)
        at = word_span(timeline, words[after])[0] if after is not None else (
            word_span(timeline, words[before])[1] if before is not None else 0.0)
        out.append({'group': g['id'], 'types': (g.get('type') or 'note').split('+'), 'said': x['text'],
                    'do': d.get('instruction') or x['text'], 'at': round(at or 0.0, 3),
                    'before': line_of(before) if before is not None else None,
                    'after': line_of(after) if after is not None else None})
    return out


def instruction_lines(found, types):
    """The INSTRUCTIONS line(s) for a planner's input: the ones whose type it handles."""
    mine = [f for f in found if set(f['types']) & set(types)]
    if not mine:
        return []
    rows = ['INSTRUCTIONS (you said these to your editor while recording; the words are cut out; do each one where it '
            'was said, unless it is impossible or against the RULES):']
    for f in mine:
        where = ' and '.join(x for x in (f'after L{f["before"]}' if f['before'] else '',
                                         f'before L{f["after"]}' if f['after'] else '') if x)
        rows.append(f"  {f['group']} {'+'.join(f['types'])} at {fmt_ts(f['at'])} ({where}): {f['do']}"
                    + (f'  [said: "{f["said"]}"]' if f['do'] != f['said'] else ''))
    return rows


def _norm(t):
    return re.sub(r'[^0-9a-zऀ-ॿ]', '', str(t).lower())


def find_words(words, line, say, kept=None):
    """The word numbers [i0, i1] where `say` is said inside a line (sentences.json entry), or None.
    kept (a test of a word number: is it in the clean video?): the kept words are searched first, so a line that
    holds the words twice (a cut take and the kept one: "That's what make- makes us human") anchors on the take that
    stays (0.9.3; before, the first match won and the item was dropped as "cut out")."""
    want = [x for x in (_norm(t) for t in str(say).split()) if x]
    if not want:
        return None
    if kept is not None:
        span = _find_in(words, [i for i in range(line['i0'], line['i1'] + 1) if kept(i)], want)
        if span:
            return span
    span = _find_in(words, list(range(line['i0'], line['i1'] + 1)), want)
    if span is None:                                     # EK-033: planned before a word of the line was corrected
        from .fixword import as_heard
        old = as_heard(words, range(line['i0'], line['i1'] + 1))
        got = _find_in([{'w': t} for _, t, _ in old], list(range(len(old))), want)
        span = [old[got[0]][0], old[got[1]][2]] if got else None
    return span


def anchor_kept(timeline, words, span):
    """An anchor stays in the clean video when its first and last words do (a short cut inside it is fine)."""
    return word_kept(timeline, words[span[0]]) and word_kept(timeline, words[span[1]])


UNTIL_SLACK = 0.3            # 1.1.2: a clip with "until" may end this much before or after those words end


def until_end(timeline, words, lines, until, at):
    """1.1.2 (the owner, 2026-12-12: "this full line should contain the same length of clip"): where a clip's
    explanation ends: the clean end of the words in "until" ({"line": "L8", "say": "Ram versus Ravan"}; the
    line may be left out when it is the anchor's). -> (clean seconds, None) or (None, why not)."""
    ln = lines.get(str(until.get('line', '')).strip())
    if not ln:
        return None, f"line {until.get('line')} doesn't exist"
    span = find_words(words, ln, until.get('say', ''), kept=lambda i: word_kept(timeline, words[i]))
    if not span:
        return None, f"\"{until.get('say')}\" is not said in {until.get('line')}"
    end = word_span(timeline, words[span[1]])[1]
    if end is None:
        return None, f"\"{until.get('say')}\" was cut out of the clean video"
    if end - at < MIN_BROLL:
        return None, f"ends {end - at:.1f} s after the clip starts (at least {MIN_BROLL:g} s)"
    return end, None


SHORT_SHARE = 0.6            # 1.1.2: a clip shorter than this share of its explanation is noted by the plan check
SHORT_FROM = 2.5             # ... when the explanation is at least this long (s)


def short_of_explanation(plan, timeline, words, lines):
    """1.1.2: the clips much shorter than what is said about them: from the clip's start to the end of its line or
    the next clip, whichever comes first. Planned quick flashes, rings and items with "until" are left alone.
    -> [(item, seconds of explaining)]."""
    items = sorted((it for it in plan.get('items', []) if it.get('type') in ('broll', 'insert') and 'at' in it
                    and not it.get('dropped')), key=lambda x: x['at'])
    out = []
    for k, it in enumerate(items):
        if it.get('until') or it.get('layout') == 'ring' or max(it.get('dur_range') or [it.get('dur', 3.0)]) < MIN_BROLL:
            continue
        ln = lines.get(str((it.get('anchor') or {}).get('line', '')).strip())
        ends = (word_span(timeline, words[i])[1] for i in range(ln['i1'], ln['i0'] - 1, -1)) if ln else ()
        end = next((e for e in ends if e is not None), None)       # the line's last kept word
        if end is None:
            continue
        nxt = items[k + 1]['at'] if k + 1 < len(items) else end
        gap = min(end, nxt) - it['at']
        if gap >= SHORT_FROM and float(it.get('dur', 0)) < SHORT_SHARE * gap:
            out.append((it, round(gap, 1)))
    return out


def _find_in(words, ws, want):
    if not ws:
        return None
    toks = [_norm(words[i]['w']) for i in ws]
    best, at = 0.0, None
    for k in range(len(toks)):
        hit = sum(1 for j, x in enumerate(want) if k + j < len(toks) and (toks[k + j] == x or
                  (len(x) > 3 and toks[k + j].startswith(x[:-1]))))
        if hit > best:
            best, at = hit, k
    if at is None or best < max(1, 0.6 * len(want)):
        return None
    return [ws[at], ws[min(len(ws) - 1, at + len(want) - 1)]]


# ---------------------------------------------------------------- your own files

def your_files(pdir):
    """Your files in output/<project>/mine/: {'by_id': {"P8": path}, 'ordered': [paths]} ("P8.mp4" fills marker P8;
    any other name, best "01-website.mp4", "02-dashboard.png" in speaking order, is offered to the planner)."""
    d = Path(pdir) / YOURS
    out = {'by_id': {}, 'ordered': []}
    if not d.exists():
        return out
    for f in sorted(d.iterdir()):
        if f.name.startswith('.') or f.suffix.lower() not in VIDEO_EXT + IMAGE_EXT:
            continue
        m = re.fullmatch(r'([PGW]\d+|PR\d+)', f.stem.upper())
        if m:
            out['by_id'][m.group(1)] = f
        else:
            out['ordered'].append(f)
    return out


def own_file(pdir, it, by_id):
    """The file of yours this place plays: the one named after its marker, or the one the plan names ("mine"). None
    when there is none."""
    f = by_id.get(it['id']) or (Path(pdir) / YOURS / str(it['mine']) if it.get('mine') else None)
    return f if f and f.exists() else None


def mine_source(path):
    """EK-020: where a hand-made file in mine/ came from (a crop of a known video, a drawing), written next to it:
    P68.mp4 -> P68.source.txt, a link and / or a few words. -> {'asset', 'title', 'url', 'author', 'official',
    'licence'} for credits.md and the description, or None (no note: your own file). EK-026: a note that ends with
    "licence: ..." (whoever wrote it looked it up) is taken at its word, instead of "unclear" and a warning."""
    import hashlib
    from . import assets
    f = Path(path)
    note = f.with_name(f.stem + '.source.txt')
    text = ' '.join(note.read_text(encoding='utf-8-sig', errors='replace').split()) if note.is_file() else ''
    if not text:
        return None
    text, _, known = (x.strip() for x in re.sub(r'(?i)\blicen[cs]e:', '\0', text, count=1).partition('\0'))
    if known:
        text = text.rstrip('.')
    m = re.search(r'https?://\S+', text)
    if not m:
        return {'asset': f'yours:{f.name}', 'title': text or f.name, 'url': None, 'author': None, 'official': True,
                'licence': known.rstrip('.') or 'added by you'}
    url = m.group(0).rstrip('.,;)')
    kind, key = assets.link_kind(url)
    pre = assets.SITE_NAMES.get(kind, kind if kind in ('x', 'giphy') else None)
    aid = f'{pre}:{key}' if pre else f"web:{hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]}"
    rec = assets.asset(aid)
    words = ' '.join(text.replace(m.group(0), ' ').split())
    official, licence = credit_kind({'asset': aid, 'licence': 'copyright with its owner, unclear'}, rec)
    if known:
        official, licence = True, known.rstrip('.')
    return {'asset': aid, 'title': rec.get('title') or words or url, 'url': rec.get('url') or url,
            'author': rec.get('author') or rec.get('channel'), 'official': official, 'licence': licence}


def your_candidate(path, want=3.0, start=0.0):
    """Your file as a candidate: placed as it is, never judged (you chose it). A video plays from `start` (the plan's
    "mine_from", seconds into your file); a GIF is copied to an mp4 first (broll/mine-copies/)."""
    from .common import ffmpeg, probe
    f = Path(path)
    base = {'c': 'yours', 'asset': f'yours:{f.parent.parent.name}/{f.name}', 'title': f.name, 'official': True,
            'yours': True, 'licence': 'your own file', 'z': 99.0, 'score': 1.0}
    if f.suffix.lower() in IMAGE_EXT:
        return {**base, 'still': True, 'file': str(f)}
    if f.suffix.lower() == '.gif':                     # a GIF loops (1.1.2): as many times as the words need
        once = float(probe(str(f)).get('duration') or 0)
        loops = max(0, math.ceil((float(want) + float(start or 0)) / once) - 1) if once > 0 else 0
        copy = f.parent.parent / 'broll' / 'mine-copies' / (f.stem + (f'-x{loops + 1}' if loops else '') + '.mp4')
        if not copy.exists() or copy.stat().st_mtime < f.stat().st_mtime:
            copy.parent.mkdir(parents=True, exist_ok=True)
            ffmpeg('-stream_loop', str(loops), '-i', str(f), '-movflags', '+faststart', '-pix_fmt', 'yuv420p',
                   '-c:v', 'libx264', '-crf', '18', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-an', str(copy))
        f = copy
    dur = float(probe(str(f)).get('duration') or want)
    a = max(0.0, min(float(start or 0), max(0.0, dur - 0.5)))
    return {**base, 'video': str(f), 'in': round(a, 3), 'out': round(min(dur, a + want), 3), 'shot': [0.0, round(dur, 3)]}


def generation_prompt(item, W, H):
    """A prompt for an AI video tool, for a picture nobody could find (the owner makes it, if they like, and drops it
    into mine/). Never for a real film's scene or a real person: that would be a fake of something real."""
    if ((item.get('subject') or {}).get('type') in ('reviewed_film', 'referenced_film', 'person')
            or item.get('type') == 'gif_slot' or item.get('kind') in ('screenshot', 'poster')):
        return None                                     # a real thing, or a picture of words: made, never generated
    shape = '16:9' if W >= H else '9:16'
    what = str(item.get('what') or '').rstrip('.')
    return (f'{shape}, cinematic, a slow push-in, soft natural light. {what}. Nobody speaks, mouths stay closed; no logos, '
            'no visible branding, no text on screen. Ambient room sound only, no dialogue, no music.')


# ---------------------------------------------------------------- the plan

def style_lines(niche, genre=None):
    from .common import card_fits
    if not card_fits(niche, genre):                     # a vlog or a tutorial isn't edited like a movie review
        return (f'STYLE: no style card for {genre} videos (the {niche} card is for other kinds): the playbook\'s numbers '
                f'apply (data/editing-playbook.md, "{genre}")'), {}
    from . import stylekinds
    if niche in stylekinds.KINDS:                       # EK-037: a card of another kind has nothing about B-roll
        return (f'STYLE {niche}: his {niche} card says nothing about B-roll: the playbook\'s numbers apply '
                f'(data/editing-playbook.md, "{niche}")'), {}
    card = load_json(ROOT / 'styles' / niche / 'style.json')
    if not card:
        return f'STYLE {niche}: no style card yet (built-in defaults: face about 40 %, a named film gets 2-4 s within 0.5 s, memes on jokes only)', {}
    t = card['targets']
    def v(*path):
        d = t
        for k in path:
            d = (d or {}).get(k)
        return d.get('target') if isinstance(d, dict) else None
    face, lag, ln = v('face_share'), v('named_thing', 'lag_s'), v('named_thing', 'length_s')
    mclip, memes, longest = v('movie_clip_length_s'), v('memes', 'per_min'), v('longest_face_s')
    line1 = (f"STYLE {niche}: face {face * 100:.0f} %" if face is not None else f'STYLE {niche}: face ?') + \
        (f"; a named film -> {ln:.1f} s of it, " + (f'{-lag:.1f} s before the name' if lag < 0 else f'{lag:.1f} s after the name')
         if ln and lag is not None else '') + \
        (f"; movie clips about {mclip:.1f} s" if mclip else '')
    line2 = (f"  memes {memes:.1f}/min" if memes is not None else '  memes ?') + \
        (f"; longest face stretch ~{longest:.0f} s" if longest else '') + \
        ('; habits: ' + '; '.join(card.get('habits') or [h['text'] for h in card.get('habits_seen', [])][:3]))
    return line1 + '\n' + line2, {'lag': lag, 'length': ln}


def references_line(project):
    """1.1.0: the planner's REFERENCES line, from project.json "references" ([{"for", "url"}] or plain links), or ''."""
    refs = [r if isinstance(r, dict) else {'url': r} for r in (project or {}).get('references') or []]
    refs = [r for r in refs if r.get('url') and not r.get('place')]     # (EK-025: a link for one place reaches it by itself)
    if not refs:
        return ''
    return ('REFERENCES (links the owner found; put each on the items whose moment it may hold, as "sources": '
            '[link, ...]; the search looks through the whole video or post): '
            + '; '.join(f"{r.get('for') or 'general'}: {r['url']}" for r in refs))


def plan_input(pdir, quiet=False):
    from .facecheck import check as face_check
    project = load_json(pdir / 'project.json', {}) or {}
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = load_json(pdir / 'transcript' / 'sentences.json') or []
    (pdir / 'broll').mkdir(exist_ok=True)
    face = load_json(pdir / 'broll' / 'face.json')
    from . import maps, oldsources, voiceonly           # EK-032: only his voice: no face to check, a picture for every second
    if voiceonly.no_face(timeline):                     # EK-028: a face in the game is not his, and he looks at the game
        face = {'stretches': []}
    elif not face or face.get('built') != timeline.get('built'):
        print('-> face check (where your face could be covered) ...', flush=True)
        face = face_check(pdir, timeline, quiet=quiet)
        face['built'] = timeline.get('built')
        save_json(pdir / 'broll' / 'face.json', face)
    film = film_of(project)
    from .common import genre_of, kind_line
    from . import twoviews                              # EK-029
    from .gaming import BROLL_LINE
    style, _ = style_lines(card_for(genre_of(pdir), settings(), pdir), genre_of(pdir))
    from . import lessons
    rule_rows = lessons.lines(pdir, 'plan')             # your learned rules that fit this video (LESSONS), or all of them (RULES)
    head = [f"FILM: {film.get('title') or '(not set: tell from the lines, or ask the owner)'}"
            f"{' (' + str(film['year']) + ')' if film.get('year') else ''}, the film reviewed. Own copy: "
            f"{film.get('own_copy') or 'none'}.", kind_line(pdir), style, *rule_rows,
            *([BROLL_LINE] if timeline.get('gaming') else []), *twoviews.broll_lines(timeline), *voiceonly.planner_lines(timeline), *oldsources.planner_lines(pdir),
            *maps.planner_lines(pdir),
            'FACE (cover if possible): ' + (' | '.join(f"{s['id']} {fmt_ts(s['clean'][0])}-{fmt_ts(s['clean'][1])} {s['note']}"
                                                       for s in face['stretches']) or 'none'),
            'LINES (clean time | raw time)']
    from .common import direction_line
    from .look import line_for_planners
    from .brief import marks_line, plan_lines
    from .reader import line_marks
    from .pictures import rule_lines, to_the_end
    before = (load_json(pdir / 'plan.json', {}) or {}).get('items') or []
    if named_only(pdir, timeline):
        head.insert(2, NAMED_LINE)
    for row in ([] if voiceonly.no_face(timeline) or named_only(pdir, timeline) else to_the_end(float(timeline.get('duration') or 0), before)) + rule_lines():   # EK-019
        head.insert(-1, row)
    if direction_line(pdir):
        head.insert(2, direction_line(pdir))
    for k, row in enumerate(plan_lines(pdir)):          # 1.3.0: the plan he approved, before everything else
        head.insert(2 + k, row)
    if line_for_planners(pdir):
        head.insert(-1, line_for_planners(pdir))
    mk = line_marks(pdir)
    if mk:
        head.insert(-1, marks_line())
    for row in instruction_lines(spoken_instructions(pdir, timeline, words, lines), SHOW_TYPES):
        head.insert(-1, row)
    from .refclip import lines as reference_lines       # 2.0.0: a moment he pointed at: its pace and layout
    for row in reference_lines(pdir, 'broll'):
        head.insert(-1, row)
    ordered = your_files(pdir)['ordered']
    if ordered:
        from .common import probe
        desc = []
        for f in ordered:
            kind = 'picture' if f.suffix.lower() in IMAGE_EXT else f"video {float(probe(str(f)).get('duration') or 0):.1f} s"
            desc.append(f'{f.name} ({kind})')
        head.insert(-1, 'YOUR FILES (output/<project>/mine/; use them first, where the lines talk about them, with '
                        '"mine": "<file name>" on the item): ' + '; '.join(desc))
    if references_line(project):                        # 1.1.0: links the owner found (fan edits, ads, posts on X)
        head.insert(-1, references_line(project))
    from . import usestory                              # 2.1.0 (010 phase 4): what he did in earlier videos of this kind
    head[1:1] = preferences_block() + usestory.hint_lines(pdir, 'planner')   # his preferences, once, near the top
    rows = []
    for ln in lines:
        ws = [k for k in range(ln['i0'], ln['i1'] + 1) if word_kept(timeline, words[k])]
        if not ws:
            continue
        a = word_span(timeline, words[ws[0]])[0]
        b = word_span(timeline, words[ws[-1]])[1]
        text = ' '.join(words[k]['w'] for k in ws)
        m = mk.get(ln['n'])
        rows.append((a, f"L{ln['n']:<4} {fmt_ts(a)}-{fmt_ts(b)} | {fmt_ts(words[ws[0]]['s'])}  \"{text}\""
                     + (f"  {{{m[0]}{': ' + m[1] if m[1] else ''}}}" if m else '')))
    total = rows[-1][0] if rows else 0
    out = pdir / 'broll' / 'plan-input.txt'
    parts_dir = pdir / 'broll' / 'parts'
    if total <= PART_MIN * 60 * 1.3:
        out.write_text('\n'.join(head + [r for _, r in rows]) + '\nWRITE: output plan.json (in the project folder)\n',
                       encoding='utf-8')
        n_parts = 1
    else:
        parts_dir.mkdir(exist_ok=True)
        n_parts = int(np.ceil(total / (PART_MIN * 60)))
        for k in range(n_parts):
            lo, hi = k * PART_MIN * 60 - 20, (k + 1) * PART_MIN * 60 + 20
            mine = [r for t, r in rows if lo <= t < hi]
            (parts_dir / f'plan-part-{k + 1:02d}.txt').write_text(
                '\n'.join(head + mine) + f'\nWRITE: broll/parts/plan-part-{k + 1:02d}.json (ids P{k + 1}01.., '
                f'G{k + 1}01.., K{k + 1}01..; the 20 s overlap with the next part is planned by that part)\n', encoding='utf-8')
        out.write_text('\n'.join(head) + f'\n(long video: {n_parts} parts in broll/parts/)\n', encoding='utf-8')
    if not quiet:
        print(f'-> planner input: {len(rows)} lines, {n_parts} part(s): {out if n_parts == 1 else parts_dir}')
        print('next: one editkaro-broll-planner helper per part (all at once), then  '
              f'python run.py broll {pdir.name} --check')
    return n_parts


def merge_parts(pdir):
    parts = sorted((pdir / 'broll' / 'parts').glob('plan-part-*.json'))
    if not parts:
        return load_json(pdir / 'plan.json')
    items, notes, film = [], [], None
    for p in parts:
        d = load_json(p) or {}
        film = film or film_of(d) or None
        items += d.get('items', [])
        if d.get('notes'):
            notes.append(d['notes'])
    plan = {'version': 1, 'film': film, 'items': items, 'notes': ' | '.join(notes)}
    save_json(pdir / 'plan.json', plan)
    return plan


def named_only(pdir, timeline=None):
    """EK-048: B-roll only for the films, games and people he names (settings "broll_only": "named", or basic mode). Never for a video of his
    voice alone: there every second needs a picture."""
    from . import voiceonly
    timeline = timeline if timeline is not None else load_json(Path(pdir) / 'timeline.json', {}) or {}
    return modes.value(pdir, 'broll_only', settings()) == 'named' and not voiceonly.no_face(timeline)


def _names_nobody(it, finds):
    """A place `named_only` leaves out: nobody is named in its subject, he did not ask for it, and it was not searched before the mode changed."""
    if it.get('type') not in ('broll', 'insert', 'gif_slot', 'face_cover') or it.get('id') in finds or it.get('by') == 'you' \
            or any(it.get(k) for k in ('mine', 'sources', 'instruction', 'asked')):
        return False
    subj = it.get('subject') or {}
    return it['type'] in ('gif_slot', 'face_cover') or subj.get('type') not in NAMED and not (subj.get('title') or subj.get('who'))


def _said_here(it, lines, marks):
    """Is the name of this place's film or person said in its line or the two before it (by sound: "Raavan" is Ravan), or does he describe a scene there?"""
    from .common import sound_key
    n = int(re.sub(r'\D', '', str((it.get('anchor') or {}).get('line'))) or 0)
    if (marks.get(n) or ('',))[0] == 'scene' or any(it.get(k) for k in ('mine', 'sources', 'instruction', 'asked')):
        return True
    keys = lambda text: {sound_key(w) for w in re.findall(r'\w+', str(text or '')) if len(w) > 3}
    subj = it.get('subject') or {}
    names = keys(subj.get('title')) | keys(subj.get('who'))
    return not names or bool(names & set().union(*(keys((lines.get(f'L{k}') or {}).get('text')) for k in (n - 2, n - 1, n))))


def names_without_picture(pdir, plan, timeline=None, words=None):
    """2.1.0: [(name, [clean seconds said])] of every person or character the video names that no plan item shows:
    the reader's people and characters and the owner's references; without a reader, names said 2+ times. A name is
    "shown" when a live item names it as whole words (what, look_for, subject, sources, mine)."""
    from .captions import _core, names_list
    pdir = Path(pdir)
    words = words if words is not None else (load_json(pdir / 'transcript' / 'words.json') or [])
    reader = load_json(pdir / 'read' / 'reader.json', {}) or {}
    project = load_json(pdir / 'project.json', {}) or {}
    wanted = []                                    # (name, words to look for in the plan)
    bare = lambda t: re.sub(r'\s*\([^)]*\)', '', str(t or '')).strip()      # "Reed (the other one)" -> "Reed"
    for s in reader.get('subjects') or []:
        if s.get('name') and (s.get('kind') or 'character') in ('character', 'person'):
            wanted.append((bare(s['name']), [bare(s['name'])] + re.findall(r'\(([^)]*)\)', str(s['name']))
                           + ([bare(s['actor'])] if s.get('actor') else [])))
    for r in project.get('references') or []:
        who = str(r.get('for') or '').strip() if isinstance(r, dict) else ''
        if who and who.lower() != 'general' and not any(w[:1].islower() for w in bare(who).split()):
            wanted.append((bare(who), [bare(who)] + re.findall(r'\(([^)]*)\)', who)))
    wanted += [(n, [n]) for n, ts in names_list(pdir, words)[0] if len(ts) >= 2 and n[:1].isupper() and not n.isupper()]
    hay = ''
    for it in plan.get('items') or []:
        if it.get('dropped') or it.get('type') in ('keep_face', 'gif_slot'):
            continue
        subj = it.get('subject') or {}
        hay += ' ' + ' '.join([str(it.get('what') or ''), str(it.get('mine') or ''), str(subj.get('who') or ''),
                               str(subj.get('title') or '')] + [str(t) for t in it.get('look_for') or []]
                              + [str(t) for t in it.get('sources') or []])
    hay = ' ' + re.sub(r'[^\w]+', ' ', hay.lower()) + ' '
    out, seen = [], set()
    for name, tokens in wanted:
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        if any(' ' + re.sub(r'[^\w]+', ' ', t.lower()).strip() + ' ' in hay for t in tokens if t.strip()):
            continue
        first = _core(name.split()[0]).lower() if name.split() else ''
        ts = []
        for w in words:
            if _core(w.get('w', '')).lower() == first:
                a = word_span(timeline, w)[0] if timeline else float(w.get('s', 0.0))
                if a is not None:
                    ts.append(round(a, 1))
        if ts:
            out.append((name, ts))
    merged = []                                    # "Aunt" then "May" a moment later: one name
    for name, ts in out:
        for m in merged:
            if len(ts) == len(m[1]) and all(0 < b - a < 1.5 for a, b in zip(m[1], ts)):
                m[0] += ' ' + name
                break
        else:
            merged.append([name, ts])
    return [(n, ts) for n, ts in merged]


def need_notes(pdir, plan, problems):
    """2.1.0 (vision 011 phase 4): writes `need` on every place that wants footage (the planner's own where it wrote
    one and it is well formed, else made by code from the reader's mark, clip_kind, subject.who and what). A badly
    formed need of the planner's is a problem. -> [notes]."""
    from . import searchsteps as ss
    marks = {}
    try:
        from .reader import line_marks
        marks = line_marks(pdir)
    except Exception:
        pass
    film = film_of(plan, load_json(pdir / 'project.json', {}))
    said, on_line = {}, {}                              # EK-019: a look the line names, when one place is on the line
    words = load_json(pdir / 'transcript' / 'words.json') or []
    for ln in load_json(pdir / 'transcript' / 'sentences.json') or []:
        said[ln['n']] = ' '.join(w['w'] for w in words[ln['i0']:ln['i1'] + 1])
    for it in plan.get('items', []):
        if it.get('type') in ('broll', 'insert', 'face_cover') and not it.get('dropped'):
            k = str((it.get('anchor') or {}).get('line', '')).lstrip('Ll')
            on_line[k] = on_line.get(k, 0) + 1
    made = 0
    for it in plan.get('items', []):
        if it.get('type') not in ('broll', 'insert', 'face_cover') or it.get('dropped') or it.get('mine') or it.get('stream') is not None:
            continue
        if not (wants_footage(it) or (it.get('subject') or {}).get('type') in ('reviewed_film', 'referenced_film')):
            continue
        nd = it.get('need')
        bad = ss.check_need(nd) if nd is not None and not (isinstance(nd, dict) and nd.get('by') == 'code') else []
        for b in bad:
            problems.append(f"{it.get('id', '?')}: {b}")
        if bad:
            continue
        try:
            n = int(str((it.get('anchor') or {}).get('line', '')).lstrip('Ll'))
        except ValueError:
            n = None
        mark = (marks.get(n) or (None,))[0]
        need = ss.derive_need(it, film, mark=mark, said=said.get(n, '') if on_line.get(str(n)) == 1 else '')
        it['need'] = need
        made += need['by'] == 'code'
    return [f'{made} place{"s" if made != 1 else ""} got their need from code (who, doing what, where); the planner\'s '
            'own wins where it wrote one: python run.py broll ' + pdir.name + ' --steps lists them'] if made else []


ABOUT_HIM = re.compile(r"\bthe owner\b|^\s*(?:his|he)\b", re.I)       # words about the creator, on a card he reads


def check_plan(pdir, quiet=False):
    """Checks plan.json and resolves every anchor to words and a clean time. -> (plan, problems)."""
    from . import pictures
    small = pictures.small_before(load_json(pdir / 'plan.json', {}))     # (before the parts are joined again)
    plan = merge_parts(pdir) or load_json(pdir / 'plan.json')
    if not plan:
        die('no plan.json yet: the planner helpers write it (see broll --plan)')
    timeline = load_json(pdir / 'timeline.json')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    lines = {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}
    from .common import genre_of
    _, card = style_lines(card_for(genre_of(pdir), settings(), pdir), genre_of(pdir))
    problems, seen = [], set()
    from . import maps, proof, streamclip
    maps.into_plan(pdir, plan)                          # EK-032: the maps of maps.json, as places of their own
    proof.into_plan(pdir, plan, timeline)               # EK-025: ... and the facts' proof cards
    turned = pictures.full_screen(plan.get('items', []), small)     # EK-019: B-roll is full screen
    only_named = named_only(pdir, timeline)             # EK-048
    looked = load_json(pdir / 'broll' / 'finds.json', {}) or {} if only_named else {}
    for it in plan.get('items', []):
        iid = it.get('id', '?')
        if iid in seen:
            problems.append(f'{iid}: the same id twice')
        seen.add(iid)
        own_moment = it.get('stream') is not None        # 1 January 2027: another moment of his own recording (streamclip.py)
        if own_moment:
            problems += [f'{iid}: {p}' for p in streamclip.fill(pdir, it)]
        if it.get('type') not in TYPES:
            problems.append(f"{iid}: type must be one of {', '.join(TYPES)}")
            continue
        an = it.get('anchor') or {}
        ln = lines.get(str(an.get('line', '')).strip())
        if not ln:
            problems.append(f"{iid}: line {an.get('line')} doesn't exist")
            continue
        span = find_words(words, ln, an.get('say', ''), kept=lambda i: word_kept(timeline, words[i]))
        if not span:
            problems.append(f"{iid}: \"{an.get('say')}\" is not said in {an.get('line')}")
            continue
        it.pop('dropped', None)                         # (words brought back with `keep` bring the item back)
        if not anchor_kept(timeline, words, span):
            it['dropped'] = 'its words were cut out of the clean video'
            continue
        if only_named and _names_nobody(it, looked):
            it['dropped'] = NAMED_DROP
            continue
        an['words'] = span
        an['src'] = words[span[0]]['s']
        lag = it.get('lag') if it.get('lag') is not None else (card.get('lag') if card.get('lag') is not None else DEFAULT_LAG)
        it['at'] = round(word_span(timeline, words[span[0]])[0] + float(lag), 3)
        if own_moment and it.get('lag') is None:
            it['at'] = round(streamclip.begin(timeline, word_span(timeline, words[span[0]])[0]), 3)
        if it.get('until'):                             # 1.1.2: the clip lasts until these words are said
            end, why = until_end(timeline, words, lines, {'line': an.get('line'), **it['until']}, it['at'])
            if why:
                problems.append(f'{iid}: "until" {why}')
            else:
                d = round(end - it['at'], 2)
                it['dur'], it['dur_range'] = d, [round(max(MIN_BROLL, d - UNTIL_SLACK), 2), round(d + UNTIL_SLACK, 2)]
        if it['type'] in ('broll', 'insert', 'face_cover') and it.get('mine'):
            if not (pdir / YOURS / str(it['mine'])).exists():
                problems.append(f"{iid}: your file mine/{it['mine']} isn't there")
            for f in ('what', 'dur'):
                if not it.get(f):
                    problems.append(f'{iid}: "{f}" is missing')
        elif it['type'] in ('broll', 'insert', 'face_cover') and not own_moment:
            for f in ('what', 'look_for', 'subject', 'dur'):
                if not it.get(f):
                    problems.append(f'{iid}: "{f}" is missing')
            if (it.get('subject') or {}).get('type') not in SUBJECTS:
                problems.append(f"{iid}: subject.type must be one of {', '.join(SUBJECTS)}")
            rng = it.get('dur_range') or [it.get('dur', 3.0)] * 2
            if not rng[0] <= it.get('dur', 0) <= rng[1]:
                problems.append(f'{iid}: dur {it.get("dur")} is outside dur_range {rng}')
        if it.get('ring_style') and it['ring_style'] not in RING_STYLES:
            problems.append(f"{iid}: ring_style must be one of {', '.join(RING_STYLES)}")
        if it.get('ring_style_cold_open') and it['ring_style_cold_open'] not in RING_STYLES:
            problems.append(f"{iid}: ring_style_cold_open must be one of {', '.join(RING_STYLES)}")
        if it['type'] == 'gif_slot':
            for f in ('emotion', 'describe', 'dur'):
                if not it.get(f):
                    problems.append(f'{iid}: "{f}" is missing (GIF slot)')
    notes_need = need_notes(pdir, plan, problems)       # 2.1.0: every place that wants footage has its need
    # two must-have items on top of each other
    ones = sorted((it for it in plan['items'] if it.get('priority') == 1 and 'at' in it), key=lambda x: x['at'])
    notes = list(notes_need)                     # (not problems: placing resolves them, the report lists them)
    try:
        from .reader import line_marks
        marks = line_marks(pdir)
    except Exception:
        marks = {}
    from . import oldsources, voiceonly          # EK-032: only his voice: every second needs a picture
    notes += oldsources.plan_notes(plan['items']) if oldsources.on(pdir) else []     # ... a prophet or a Guru: no picture of him
    notes += maps.plan_notes(plan['items'])
    notes += streamclip.note(pdir, plan)
    notes += voiceonly.check_notes(pdir, plan, timeline) if voiceonly.on(timeline) else \
        pictures.full_screen_notes(plan['items'], turned, marks)
    for a, b in zip(ones, ones[1:]):
        if b['at'] < a['at'] + a.get('dur', 3.0) - 0.2:
            one = next((x['id'] for x in (a, b) if x.get('type') == 'map'), None)        # EK-032: a map goes first
            notes.append(f"{a['id']} and {b['id']} (both must-have) overlap at {fmt_ts(b['at'])}: "
                         + (f'{one} goes first (a map), the other may not fit' if one else 'the second may not fit'))
    for it, gap in short_of_explanation(plan, timeline, words, lines):
        notes.append(f"{it['id']} at {fmt_ts(it['at'])}: {float(it.get('dur', 0)):.1f} s of clip for {gap:.1f} s of "
                     f"explaining (to the end of {it['anchor']['line']} or the next clip): \"until\" makes it match")
    silent = [it['id'] for it in plan['items'] if only_named and it.get('type') in ('broll', 'insert') and not it.get('dropped')
              and it['id'] not in looked and not _said_here(it, lines, marks)]
    if silent:                                   # EK-048: a named film shown where he doesn't speak of it is what this video goes without
        notes.append(f"{len(silent)} place{'s' if len(silent) != 1 else ''} where the name isn't said just before: {', '.join(silent)}. B-roll only for what he "
                     'names: keep one only where he describes a scene of it (heard another way in the words counts too), take the others out')
    third = [it['id'] for it in plan['items'] if not it.get('dropped')
             and any(ABOUT_HIM.search(str(it.get(f) or '')) for f in ('what', 'describe'))]
    if third:                                    # EK-020: he reads the cards himself
        notes.append(f"the creator reads \"what\" on the cards: write \"Your ...\" and \"you\", not \"the owner\" or "
                     f"\"his\": {', '.join(third)}")
    save_json(pdir / 'plan.json', plan)
    try:                                    # 2.1.0: a person or character said in the video that no place shows
        for name, ts in names_without_picture(pdir, plan, timeline, words):
            notes.append(f"{name} (said at {', '.join(fmt_ts(t) for t in ts[:3])}{' ...' if len(ts) > 3 else ''}): "
                         'no picture planned')
    except Exception:
        pass
    try:                                    # 2.1.0: what a link of his would change in the next search
        project = load_json(pdir / 'project.json', {}) or {}
        finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
        live = [{**it, 'sources': effective_sources(it, project)} for it in plan['items']
                if it.get('type') not in ('keep_face', 'proof', 'map') and not it.get('dropped') and it.get('stream') is None]
        note = links_news(live, finds)
        if note:
            notes.append(note + ' (python run.py broll ' + pdir.name + ')')
        linked = [it['id'] for it in live if it['sources'] and reference_links(it, project)]
        if linked:                          # one line, not one per place (a long plan stays readable)
            notes.append(f"your links are searched first at {len(linked)} place{'s' if len(linked) != 1 else ''}: "
                         + ', '.join(linked))
    except Exception:
        pass
    if not quiet:
        kinds = {}
        for it in plan['items']:
            kinds[it.get('type')] = kinds.get(it.get('type'), 0) + 1
        dropped = [it['id'] for it in plan['items'] if it.get('dropped') and it['dropped'] != NAMED_DROP]
        nobody = [it['id'] for it in plan['items'] if it.get('dropped') == NAMED_DROP]
        print(f"-> plan: {', '.join(f'{v} {k}' for k, v in kinds.items())}"
              + (f"; {len(dropped)} dropped (words cut out): {', '.join(dropped)}" if dropped else '')
              + (f"; {len(nobody)} left out ({modes.why(pdir, 'broll_only')}: B-roll only where a film, a game or a person is named; one he wants: "
                 f"\"asked\": true on it): {', '.join(nobody)}" if nobody else ''))
        for p in problems:
            print('   PROBLEM ' + p)
        for n in notes:
            print('   NOTE ' + n)
        for ln in [] if only_named else pictures.quarter_lines(pictures.picture_times(plan['items']), float(timeline.get('duration') or 0)):
            print('   ' + ln)
        if not problems:
            own = [it for it in plan['items'] if not it.get('dropped') and it.get('type') != 'keep_face']
            print(f'   the plan is good. next: python run.py broll {pdir.name} --place   (nothing to search: only his own recording)' if own and all(it.get('stream') is not None for it in own) else
                  f'   the plan is good. next: python run.py broll {pdir.name}   (the search; long, in the background)')
    return plan, problems


# ---------------------------------------------------------------- the search

def _video_sources(queries, film, notes, per_query=2, name=None, year=None, names=None, fan=False, seen=None):
    """YouTube sources for some searches: [{'asset', 'title', 'official', 'fp', 'video'}], fingerprinted once.
    With a name (the film or person the item shows), only videos whose title names it (and no other year) count:
    an official trailer of another film is never a candidate. names (1.2.0): [(name, year)], any of them will do (a
    fan edit names the character or the actor). fan (1.2.0, the ladder's second step): the first hits, official or
    not (fan edits, scene packs; never other creators' reviews or reactions: the search leaves those out)."""
    from . import assets
    out, seen = [], set() if seen is None else seen
    want = names or ([(name, year)] if name else [])
    rounds = []                                 # 2.1.0 (vision 009): every search first, then the downloads in the same order
    for q in queries:
        hits = assets.youtube_search(q)
        named = [h for h in hits if not want or any(assets.names_it(h['title'], n, y) for n, y in want if n)]
        notes.append({'source': 'youtube' + (' (fan edits, scene packs)' if fan else ''), 'query': q,
                      'results': len(hits), 'naming_it': len(named)})
        hits = named
        kept = hits[:per_query] if fan else [h for h in hits if h['official']][:per_query] or hits[:1]
        rounds.append((notes[-1], kept))
    _prefetch_copies([h for _, kept in rounds for h in kept], seen)
    for note, kept in rounds:
        for h in kept:
            src = _fetch_source(h, film, seen)
            if src:
                out.append(src)
        note['kept'] = len(kept)
    return out


def _source_key(h):
    """The key _fetch_source() keeps in `seen` for a result."""
    site = h.get('site') or 'yt'
    return h['id'] if site == 'yt' else f"{site}:{h['id']}"


def _prefetch_copies(hits, seen):
    """2.1.0 (vision 009): the 360p copies _fetch_source() is about to fetch for these results, a few at a time
    (downloads.py; nothing with "downloads_at_once": 1). The loop then finds them ready."""
    from . import assets, downloads
    jobs, keys = [], set(seen)
    for h in hits:
        if _source_key(h) in keys:
            continue
        keys.add(_source_key(h))
        site = h.get('site') or 'yt'
        jobs.append(downloads.job(assets.search_copy, h['id'], site, group=f"{site}:{h['id']}"))
    downloads.prefetch(jobs)


def _fetch_source(h, film, seen):
    """One YouTube result as a source ({'asset', 'title', 'official', 'fp', 'video'}): its small copy fetched and
    fingerprinted, its record kept. None when it was taken already or the copy could not be made."""
    from . import assets, moments
    site = h.get('site') or 'yt'              # 2.1.0: 'dm' (Dailymotion) and 'ia' (the Internet Archive) too
    key = _source_key(h)
    if key in seen:
        return None
    seen.add(key)
    aid = f"{site}:{h['id']}"
    copy = assets.search_copy(h['id'], site)
    if not copy:
        return None
    fp = moments.fingerprint(copy, assets.library() / site / h['id'])
    if fp is None:
        return None
    assets.remember(aid, source=assets.SITES[site][0], url=assets.source_url(site, h['id']), title=h['title'],
                    channel=h['channel'], channel_id=h.get('channel_id'), published=h.get('published'),       # (EK-024)
                    official=h['official'], duration=h['duration'], folder=f"{site}/{h['id']}",
                    licence='studio copyright; used as short review clips' if h['official'] else
                    h.get('licence') or 'unofficial upload: copyright unclear', film=film)
    return {'asset': aid, 'title': h['title'], 'official': h['official'], 'fp': fp, 'video': str(copy)}


def steps_on():
    """2.1.0 (vision 011): the search goes step by step from the place's need (settings "search_steps")."""
    return bool(settings().get('search_steps', True))


VIDEO_SITES = ('youtube', 'dailymotion', 'archive')     # 2.1.0 (vision 012 phase 3): the sites, in the default order
OLD_MATERIAL_YEAR = 2000     # the Internet Archive is asked for a film or serial from this year or before
OTHER_SITE_STEPS = 3         # a site after YouTube takes at most this many search steps for a place


def video_sites(hint=None):
    """The video sites in the owner's order (settings "broll_video_sites", default youtube, dailymotion, archive); a name
    that is not a site is ignored. YouTube is always searched (put first when the list leaves it out). hint: a site the
    researcher says the subject lives on (a TV serial on Dailymotion), searched first. ["youtube"] = as before 2.1.0."""
    want = settings().get('broll_video_sites')
    want = [str(x).strip().lower() for x in want] if isinstance(want, list) else list(VIDEO_SITES)
    out = [x for x in dict.fromkeys(want) if x in VIDEO_SITES]
    if 'youtube' not in out:
        out.insert(0, 'youtube')
    hint = str(hint or '').strip().lower()
    if hint in out and len(out) > 1:
        out.remove(hint)
        out.insert(0, hint)
    return out


def _site_search(site):
    from . import assets
    return {'youtube': assets.youtube_search, 'dailymotion': assets.dailymotion_search,
            'archive': assets.archive_search}[site]


def _site_wanted(site, need, run_so_far):
    """After YouTube (or the first site): Dailymotion when what was run gave too few; the Internet Archive too, for old
    material (a film or serial from OLD_MATERIAL_YEAR or before, or when the researcher named it)."""
    from . import searchsteps as ss
    if site == 'archive':
        _, year = ss.film_of(need)
        try:
            if not (year and int(str(year)[:4]) <= OLD_MATERIAL_YEAR) and run_so_far.get('hint') != 'archive':
                return False
        except ValueError:
            return False
    return True


def stop_on():
    """EK-017 phase 2: a place with a clear match takes no more videos (settings "stop_at_clear_match")."""
    return bool(settings().get('stop_at_clear_match', True))


def scenes_on():
    """EK-017 phase 2: a scene known by its title is fetched alone (settings "scene_links")."""
    return bool(settings().get('scene_links', True))


def _step_sources(item, film, notes, need, own, names=(), seen=None, site_hint=None, project=None, clear=None,
                  scenes=False):
    """2.1.0, the search steps (searchsteps.py): video sources for one place. Each step is one search, judged by its
    titles (how many name everyone who must be seen); it stops at the first step with enough; the results are scored
    by their titles before anything is downloaded, and only the best few are fetched. YouTube first; the other sites of
    `broll_video_sites` (Dailymotion, then the Internet Archive for old material) when what was found is too few (or
    first, when the researcher says the subject lives there). -> (sources, run) where run has the steps taken.
    EK-017 phase 2, fewer downloads: clear(sources) says whether the place has a clear match now: the videos are then
    fetched one by one, best title first, and the first one that makes it clear is the last one (run['stopped']).
    scenes: a title that is the very scene is fetched alone (run['scene'], its id)."""
    from . import assets, searchsteps as ss, youtube
    seen = set() if seen is None else seen
    from . import queries
    out, whole = [], {'hits': [], 'steps': [], 'enough': False, 'worked': [], 'skipped': []}
    stopped = scene = None
    sites = video_sites(site_hint)
    for n, site in enumerate(sites):
        refused = youtube.resting() and not out         # EK-017: enough titles, but YouTube gives none of them now
        if stopped or (n and ((whole['enough'] and not refused) or not _site_wanted(site, need, {'hint': site_hint}))):
            continue
        before = [t['query'] for t in notes if str(t.get('source')).startswith(site)]
        worked, failed = queries.memory_for(need, site, project)       # 2.1.0 (011 phase 5): searches remembered
        failed = [q for q in failed if q not in worked]
        whole['worked'] += worked
        whole['skipped'] += failed
        search = _site_search(site)
        try:
            run = ss.run(need, search, own=own, names=names, tried_before=before + failed, worked=worked,
                         limit=None if site == 'youtube' else OTHER_SITE_STEPS)
        except Exception as e:
            if site == 'youtube':
                raise
            print(f'  {site}: the search failed ({str(e)[:80]}), skipped', flush=True)
            continue
        whole = {**whole, 'hits': whole['hits'] + run['hits'], 'steps': whole['steps'] + run['steps'],
                 'enough': whole['enough'] or run['enough']}
        kept = ss.choose(run['hits'], need)
        known = ss.known_scene(kept, need) if scenes else None
        if not known and not clear:
            _prefetch_copies(kept, seen)        # 2.1.0 (vision 009): their 360p copies a few at a time
        by_q, got_q = {}, {}
        for k, h in enumerate(kept, 1):
            by_q[h['query']] = by_q.get(h['query'], 0) + 1
            src = _fetch_source(h, film, seen)
            if not src:                         # (gone, or refused for now: the next one)
                continue
            src['score'] = h['score']
            src['why_score'] = ', '.join(h['why'])
            out.append(src)
            got_q.setdefault(h['query'], []).append(src['asset'])
            if h is known:
                scene = src['asset']
                stopped = f'the scene itself by its title: "{h["title"][:70]}"'
            elif clear and clear(out):
                stopped = f'a clear match after {len(out)} video{"s" if len(out) != 1 else ""}'
            if stopped:
                whole['saved'] = len(kept) - k
                break
        for st in run['steps']:
            notes.append({'source': site, 'query': st['query'], 'results': st['results'],
                          'naming_it': st['naming_all'],
                          'naming_all': st['naming_all'], 'naming_film': st['naming_film'], 'step': st['step'],
                          'step_name': st['name'], 'why': st['why'], 'verdict': st['verdict'],
                          'kept': by_q.get(st['query'], 0), 'downloaded': len(got_q.get(st['query'], [])),
                          'assets': got_q.get(st['query'], [])})
    if stopped:
        whole.update(stopped=stopped, scene=scene)
    return out, whole


def _queries(item, film):
    subj = item.get('subject') or {}
    title = subj.get('title') or (film or {}).get('title') or ''
    year = subj.get('year') or ((film or {}).get('year') if subj.get('type') == 'reviewed_film' else None) or ''
    trailer = [f'{title} {year} official trailer'.replace('  ', ' ').strip(), f'{title} {year} official teaser'.replace('  ', ' ').strip()]
    return [q for q in (item.get('search') or []) if q], [q for q in trailer if title]


def stock_sources(queries, tried):
    """Stock clips for these searches, ready for the match (a place or a thing as it is today)."""
    from . import assets, moments
    out = []
    for q in queries:
        vids = assets.stock_videos(q)
        tried.append({'source': 'stock', 'query': q, 'results': len(vids)})
        for v in vids:
            fp = moments.fingerprint(Path(v['file']), Path(v['file']).with_suffix(''))
            if fp:
                out.append({'asset': v['id'], 'title': f"stock: {v['author']}", 'official': True, 'fp': fp, 'video': v['file']})
    return out


def search_item(item, film, extra=None, project=None, thorough=False, history=None):
    """-> finds entry: {status, tried, candidates, suggest, loose}. extra (1.5.0, the researcher): {'pool': [sources of
    the item's subject], 'pictures', 'fan_search', 'gif_search', 'look_for', 'names', 'playful', 'taken'}: the pool is
    searched with the official videos, its maps give candidates, the researcher's searches steer the ladder. EK-018:
    'low' is the low-quality library moment that would have covered the place: a better copy of it is searched
    (better_query); a low-quality library source ('is_low') comes last, only when nothing clear was found (low_last).
    EK-017 phase 2: no more videos once the place has a clear match, a known scene alone; thorough: every one of them, as
    before (a place asked for by name: broll --again P6, which is how a place the judge left empty is searched again).
    EK-032 phase 2: history ({line: the year he tells about}), only for a documentary: old pictures first (oldsources.py)."""
    from . import assets, moments, oldsources, youtube
    extra = extra or {}
    is_low = extra.get('is_low') or (lambda aid: '')
    if extra.get('library_only'):        # 2.1.0 (010 phase 3): the library first: the judge sees its moments alone; the
        from . import libraryfirst       # internet is searched only if the library has nothing to show after all
        found = libraryfirst.find_for(item, extra)
        if found:
            return found
    if extra.get('fan_search') or extra.get('gif_search'):
        item = {**item, **({'fan_search': extra['fan_search']} if extra.get('fan_search') else {}),
                **({'gif_search': extra['gif_search']} if extra.get('gif_search') else {})}
    st = (item.get('subject') or {}).get('type')
    texts = [t for t in (item.get('look_for') or []) + list(extra.get('look_for') or []) if t]
    dur = float(item.get('dur', 3.0))
    tried, sources, stills = [], [], []
    own, trailers = _queries(item, film)
    want_text = item.get('kind') in ('text_card', 'screenshot', 'poster')
    subj = item.get('subject') or {}
    name = subj.get('title') or ((film or {}).get('title') if st == 'reviewed_film' else None)
    year = subj.get('year') or ((film or {}).get('year') if st == 'reviewed_film' else None)
    run = None
    need = None
    if steps_on() and (st in ('reviewed_film', 'referenced_film') or (st == 'person' and name
                                                                      and item.get('kind') in VIDEO_KINDS)):
        from . import searchsteps as ss
        need = ss.derive_need(item, film, extra=extra, fresh=False)
        if not (need.get('must') or ss.film_of(need)[0]):
            need = None                 # nothing to measure the titles by: the searches as before
    # 1.1.0: the owner's own links (fan edits, ads, posts on X ...): searched inside like everything else. 1.5.0: the
    # subject's pool (the researcher's links and searches, the library's mapped sources) too; a source meant for other
    # places of the subject only joins when nothing is named for this one. (EK-017 phase 2: looked at before the place's
    # own videos: with them it may be clear already after the first one.)
    link_notes = []
    given_v, given_p = assets.given_sources(item.get('sources'), link_notes) if item.get('sources') else ([], [])
    pool = [p for p in extra.get('pool') or [] if not p.get('gif') and not (p.get('library') and is_low(p['asset']))]
    pool_here = [p for p in pool if not p.get('for') or item.get('id') in p['for']]

    def clear(own_v):
        """Does this place have a clear match now: in his links, its subject's pool, or the videos fetched for it?"""
        here = {s['asset']: s for s in pool_here + given_v + own_v if not is_low(s['asset'])}
        return bool(texts and here) and moments.candidates(list(here.values()), texts, dur, want_text)[1] == 'strong'
    fewer = {'clear': clear if stop_on() and not thorough else None, 'scenes': scenes_on() and not thorough}
    if need and st in ('reviewed_film', 'referenced_film'):
        order = own + trailers if st == 'referenced_film' else trailers + own
        sources, run = _step_sources(item, film, tried, need, order, names=extra.get('names') or (),
                                     site_hint=extra.get('site'), project=project, **fewer)
    elif st in ('reviewed_film', 'referenced_film'):
        order = own + trailers if st == 'referenced_film' else trailers + own
        sources = _video_sources(order[:3], film, tried, name=name, year=year)
    elif history is not None and st in oldsources.SUBJECTS:
        sources, stills = oldsources.search(item, tried, history, thorough)
    elif st in ('art', 'person'):
        for q in (item.get('search') or [item.get('what', '')])[:2]:
            got = assets.wikimedia(q)
            if st == 'person' and name:         # a picture of someone else is never a candidate
                got = [g for g in got if assets.names_it(g.get('title', ''), name)]
            tried.append({'source': 'wikimedia', 'query': q, 'results': len(got)})
            stills += got
        if st == 'art' and film:
            sources = _video_sources([f"{film.get('title', '')} {film.get('year', '')} official trailer"], film, tried,
                                     name=film.get('title'), year=film.get('year'))
        if st == 'person' and name and item.get('kind') in VIDEO_KINDS:   # footage of the person (an interview ...)
            if need:
                more, run = _step_sources(item, film, tried, need, own, names=extra.get('names') or (),
                                          site_hint=extra.get('site'), project=project, **fewer)
                sources = sources + more
            else:
                sources = _video_sources(own[:2], film, tried, per_query=1, name=name)
    elif st in ('place', 'thing'):
        for q in (item.get('search') or [item.get('what', '')])[:1]:
            sources += stock_sources([q], tried)
            got = assets.wikimedia(q)
            tried.append({'source': 'wikimedia', 'query': q, 'results': len(got)})
            stills += got
    old = history is not None and any(oldsources.facts(s) for s in stills)     # old pictures: no fan edits, no GIFs to look for
    if st in ('reviewed_film', 'referenced_film'):
        imgs = assets.tmdb_images(subj.get('title') or film.get('title', ''), subj.get('year'))
        if imgs:
            tried.append({'source': 'tmdb', 'query': subj.get('title'), 'results': len(imgs)})
            stills += imgs
    tried += link_notes
    given_ids = {s['asset'] for s in given_v} | {p['id'] for p in given_p}
    sources = sources + given_v
    stills = stills + given_p
    have = {s['asset'] for s in sources}
    sources = sources + [p for p in pool_here if p['asset'] not in have]
    stills = stills + [p for p in extra.get('pictures') or [] if not p.get('for') or item.get('id') in p['for']]
    cands, status = moments.candidates(sources, texts, dur, want_text) if sources else ([], 'none')
    loose = False
    if status != 'strong' and item.get('also_ok') and sources:
        c2, s2 = moments.candidates(sources, [item['also_ok']], dur, want_text)
        if RANK[s2] > RANK[status]:
            cands, status, loose = c2, s2, True
    mine = []
    if given_v:
        mine, s3 = moments.candidates(given_v, texts or [item.get('what', '')], dur, want_text, n=GIVEN_SHOWN)
        cands = with_given(cands, mine, given_ids)
        if status == 'none' and mine:
            status = s3
        measure_links(given_v)
    low_first = bool(extra.get('low')) and (status != 'strong' or is_low(cands[0]['asset']))
    waits = youtube.resting()               # EK-017: YouTube refuses for now: no more of its searches for this place, they
    if waits and (status != 'strong' or low_first) and wants_footage(item):    # come with the line at the search's end
        youtube.put_off(f"search: more for {item.get('id')}")
    if low_first and not waits:             # EK-018: the same moment, a better copy
        q = better_query(item, film, extra['low'])
        more = _video_sources([q], film, tried, names=fan_names(item, film),
                              seen={s['asset'].removeprefix('yt:') for s in sources}) if q else []
        if more:
            sources = sources + more
            c2, s2 = moments.candidates(sources, texts + [extra['low']['s']['what']], dur, want_text)
            if RANK[s2] >= RANK[status]:
                cands, status, loose = c2, s2, False
                if given_v:
                    cands = with_given(cands, mine, given_ids)
    # 1.2.0, the ladder (the owner: "the first option is YouTube official source or fan made edits or anything. Then
    # GIF is a easy way out"): his links and official videos first (above); nothing clear yet -> fan edits and scene
    # packs of the character or the actor; still nothing clear -> GIFs; then pictures, then a purple card.
    scene = (run or {}).get('scene')            # EK-017 phase 2: the scene itself is there: no fan edits to look through
    if status != 'strong' and not scene and not waits and wants_footage(item) and not old \
            and settings().get('broll_fan_material', True):
        fan_q = fan_queries(item)
        if run is not None:             # 2.1.0: never the same search again, and the place's cap counts these too
            from . import searchsteps as ss
            asked = [t['query'] for t in tried if str(t.get('source')).startswith('youtube')]
            room = max(0, int(settings().get('search_steps_max', 6) or 6) - len(asked))
            fan_q = [q for q in fan_q if not ss.near_repeat(q, asked)][:room]
        more = _video_sources(fan_q, film, tried, per_query=FAN_PER_QUERY, names=fan_names(item, film), fan=True,
                              seen={s['asset'] for s in sources}) if fan_q else []
        if more:
            sources = sources + more
            c2, s2 = moments.candidates(sources, texts, dur, want_text)
            if RANK[s2] >= RANK[status]:                 # the exact moment, now among the fan edits too
                cands, status, loose = c2, s2, False
                if given_v:
                    cands = with_given(cands, mine, given_ids)
    for c in cands:
        src = next(s for s in sources if s['asset'] == c['asset'])
        c['video'] = src['video']
        if src.get('gif'):                      # 2.1.0: a GIF from a page (the owner's link, a researcher's)
            c['gif'], c['site'] = True, src.get('site')
    cands = by_quality(cands, reorder=status != 'strong')     # a clear match stays first
    if scene and status != 'strong' and scene not in {c['asset'] for c in cands[:SHEET_SHOWN]}:
        src = next(s for s in sources if s['asset'] == scene)       # its best moment is on the sheet, and look_harder
        best, _s = moments.candidates([src], texts or [item.get('what', '')], dur, want_text, n=1)   # shows all of it
        cands = _into_top(cands, by_quality([{**c, 'video': src['video']} for c in best]), given_ids, SHEET_SHOWN,
                          keep_others=2)
    if scene and status == 'none' and any(c['asset'] == scene for c in cands):
        status = 'weak'                                             # (no moment stands out, but it is the scene: the judge)
    titled = [s for s in pool if (s.get('by_title') or s.get('fresh')) and item.get('id') in (s.get('for') or [])]
    if titled and status != 'strong' and not {c['asset'] for c in cands[:SHEET_SHOWN]} & {s['asset'] for s in titled}:
        best, _s = moments.candidates(titled, texts, dur, want_text, n=1)     # EK-018: the library's own video that names
        for c in best:                                                        # this place in its title: seen by the judge
            c['video'] = next(s['video'] for s in titled if s['asset'] == c['asset'])
        cands = _into_top(cands, by_quality(best), given_ids, SHEET_SHOWN, keep_others=2)
        status = 'weak' if status == 'none' and best else status
    low = []
    if extra.get('pool'):                                     # 1.5.0: the stretches the maps say fit this place
        from .research import map_candidates
        mapped = map_candidates({**item, 'look_for': texts}, extra['pool'], extra.get('names') or [],
                                extra.get('playful', True), extra.get('taken'), adjust=extra.get('adjust'))
        low, mapped = [c for c in mapped if c.get('low')], [c for c in mapped if not c.get('low')]
        if mapped:
            for c in mapped:
                c['q'] = c.get('q') or {}
            cands = (cands[:1] + mapped + cands[1:]) if status == 'strong' else \
                _into_top(cands, mapped, given_ids, SHEET_SHOWN, keep_others=2)   # (2.1.0: given_first runs last)
            status = 'weak' if status == 'none' else status
        pool_gifs = [p for p in extra['pool'] if p.get('gif') and (not p.get('for') or item.get('id') in p['for'])]
        for g in pool_gifs[:GIF_SHOWN]:
            length = _length(g['video'])
            cands.append({'asset': g['asset'], 'title': g.get('title'), 'official': False, 'video': g['video'],
                          'in': 0.0, 'out': round(min(dur, length), 3), 'shot': [0.0, round(length, 3)], 'at': 0.0,
                          'score': 0.0, 'z': 0.0, 'gif': True, 'found': True})
            status = 'weak' if status == 'none' else status
    alongside = gifs_alongside(item, dur, need)
    if (status != 'strong' or alongside) and wants_footage(item) and not old:
        gifs = other_kind_of_source(item, texts, dur, tried, need)
        if gifs:
            cands = _into_top(cands, gifs[:GIF_SHOWN], given_ids, SHEET_SHOWN, keep_others=2)
            # a GIF always goes to the judge: it decides (2.1.0: also beside a clear clip, for a short or mood place)
            status = 'weak' if status in ('none', 'strong') else status
    pics, n_given_pics = [], 0
    if stills:
        ranked = moments.still_scores(stills, texts or [item.get('what', '')])
        mine_p = [r for r in ranked if r[0]['id'] in given_ids][:GIVEN_SHOWN]
        other = [r for r in ranked if r[0]['id'] not in given_ids]
        n_other = max(0, 6 - len(cands) - len(mine_p)) if cands and not old else 4
        for im, sc, z in mine_p + other[:n_other]:
            pics.append({'asset': im['id'], 'title': im.get('title'), 'official': im['id'].startswith('tmdb'),
                         'still': True, 'file': im['file'], 'score': sc, 'z': z, **oldsources.facts(im)})
        n_given_pics = len(mine_p)
        if status == 'none' and ranked:
            status = 'weak'                     # pictures always go to the judge: it decides
    if n_given_pics:                            # the owner's pictures: among the ones the judge sees
        cands = with_given_pictures(cands, pics[:n_given_pics], given_ids) + pics[n_given_pics:]
    elif old:
        cands = oldsources.order(cands, pics)
        status = 'weak' if status == 'strong' else status        # (a clear stock clip never keeps an old picture from the judge)
    else:
        cands = cands + pics
    if given_ids:                               # 2.1.0: whatever happened above, each of his links is on the sheet
        for c in mine:
            src = next((x for x in sources if x['asset'] == c['asset']), None)
            if src and not c.get('video'):
                c['video'] = src['video']
        cands = given_first(cands, given_ids, mine)
    snap = extra.get('snapshot')
    cinema = (lambda aid: snap.steps.get(aid) == 0) if snap and snap.climb else None
    cands, status = low_last(cands, status, low, is_low, given_ids, cinema)
    cands = small_gifs_last(cands, given_ids)[:6]
    newer = {s['asset']: s['fresh'] for s in pool if s.get('fresh')}
    for k, c in enumerate(cands, 1):
        c['c'] = f'C{k}'
        if c['asset'] in given_ids:
            c['given'] = True
        if scene and c['asset'] == scene:
            c['scene'] = True
        if c['asset'] in newer:                 # EK-024: a newer official video: the judge is told so
            c['fresh'] = newer[c['asset']]
    out = {'status': status, 'tried': tried, 'candidates': cands, 'suggest': cands[0]['c'] if cands else None,
           'loose': loose}
    if run is not None:                         # 2.1.0: the need, the steps taken, and why a place may stay empty
        from . import searchsteps as ss
        out['need'], out['steps'] = need, run['steps']
        out['diagnosis'] = ss.diagnosis(run['steps'], need)
        if run.get('stopped'):
            out['stopped'] = {'why': run['stopped'], 'videos_saved': run.get('saved') or 0}
        if run.get('worked') or run.get('skipped'):      # 2.1.0 (011 phase 5): what the remembered searches did here
            out['remembered'] = {'worked': run.get('worked') or [], 'skipped': run.get('skipped') or []}
    return out


def better_query(item, film, low):
    """EK-018: the search for a better copy of a low-quality library moment: who and which film, and the words of what
    happens in it ("Hanuman Ramayan burning tail palace scene")."""
    from .libraryfirst import _tokens
    ch, actor = who_of(item)
    title, _year = _film_of(item, film)
    lead = [x for x in ((ch or actor, title) if title else (ch, actor)) if x]
    if not lead:
        return None
    words = _tokens(low['s'].get('what'), _tokens(' '.join([*lead, actor or ''])))[:4]
    return ' '.join([*lead, *words, 'scene'])


def measure_links(sources):
    """EK-018: the owner's links are measured too (once, about a second each), so the library knows which are low for a
    later video. In this one they keep their place: he chose them for it."""
    from . import quality
    for s in sources:
        try:
            quality.of(s['asset'], s['video'])
        except Exception:                       # (a file that can't be read: not measured)
            pass


def low_last(cands, status, low, is_low, given_ids=(), cinema=None):
    """EK-018: a place's low-quality library clips ('low': why, for the judge) -> (candidates, status). A clear match that
    is not low: they are left out. Else one of them, the last on the judge's sheet, and the judge always chooses (never
    the quick check). The owner's own links are not touched. low: the ones the library's maps gave. cinema (EK-024):
    is it filmed in a cinema? Then a sharp still picture stands before it on the sheet: it may be used instead."""
    for c in cands:
        if not c.get('still') and c['asset'] not in given_ids and is_low(c['asset']):
            c['low'] = is_low(c['asset'])
    fine = [c for c in cands if not c.get('low')]
    low = low + [c for c in cands if c.get('low')]
    if not low or (status == 'strong' and fine and not cands[0].get('low')):
        return fine, status
    still = next((c for c in fine if c.get('still')), None) if cinema and cinema(low[0]['asset']) else None
    if still and still not in fine[:SHEET_SHOWN - 1]:
        fine = [c for c in fine if c is not still]
        fine.insert(SHEET_SHOWN - 2, still)
    if still:
        still['instead'] = True
    return fine[:SHEET_SHOWN - 1] + low[:1] + fine[SHEET_SHOWN - 1:], 'weak'


GIF_MIN_H = 480            # EK-019: a GIF with fewer lines is small: soft and blocky when it fills the screen


def is_gif(c):
    return bool(c.get('gif')) or str(c.get('asset', '')).startswith(('giphy:', 'tumblr:', 'klipy:'))


def is_video(c):
    """A video of the place on the judge's sheet: no picture, no GIF, no low-quality library clip, no whole source."""
    return not (c.get('still') or c.get('whole') or c.get('low') or is_gif(c))


def small_gifs_last(cands, given_ids=()):
    """EK-019, the owner's review (a GIF of 270 lines filled the screen while a video of the same moment was on the sheet):
    each GIF under GIF_MIN_H lines is marked ('small': its lines) and comes after the videos the judge sees, before a
    low-quality library clip. The owner's own links are not touched."""
    from . import assets
    for c in cands:
        if is_gif(c) and c['asset'] not in given_ids:
            h = (c.get('q') or {}).get('height') or (assets.height_of(c['video']) if c.get('video') else None)
            if h and int(h) < GIF_MIN_H:
                c['small'] = int(h)
    top = sorted(cands[:SHEET_SHOWN], key=lambda c: 2 if c.get('low') else 1 if c.get('small') else 0)
    return top + cands[SHEET_SHOWN:]


def small_gif_problem(item, c, cands, p):
    """EK-019: why this answer of a judge can't go full screen: a small GIF, with a video on the sheet, and no word on why
    no video shows the moment ("no_video"). '' = fine: a small picture he asked for, a ring, no video there."""
    if not c.get('small') or p.get('by') == 'you' or item.get('asked') or item.get('layout') in ('corner', 'ring') \
            or str(p.get('no_video') or '').strip():
        return ''
    sheet = [x for x in cands if not x.get('whole')][:SHEET_SHOWN]            # what the judge saw
    videos = [x['c'] for x in sheet if is_video(x)]
    return f"a small GIF ({c['small']} lines) can't fill the screen while a video is there ({', '.join(videos)})" if videos else ''


RANK = {'none': 0, 'weak': 1, 'strong': 2}
FAN_PER_QUERY = 2          # 1.2.0, the ladder: fan edits and scene packs kept per search (2 searches an item)
GIF_COUNT = 4              # ... GIFs fetched for an item still without a clear clip (GIPHY: 100 searches an hour)
GIF_SHOWN = 2              # ... of them, on the judge's sheet
QUALITY_PENALTY = 0.5      # 1.2.0: a soft, marked or low (under 720p) source counts as this much less sure (z)
NOT_FOOTAGE = ('still', 'text_card', 'screenshot', 'poster')


def who_of(item):
    """1.2.0: (character, actor) an item shows, from subject.who ("Hanuman (Dara Singh)"), else the person's
    name for a person item: (None, name)."""
    subj = item.get('subject') or {}
    who = ' '.join(str(subj.get('who') or '').split())
    if not who:
        return (None, subj.get('title')) if subj.get('type') == 'person' else (None, None)
    m = re.match(r'^(.*?)\s*\((.*?)\)$', who)
    if m:
        return m.group(1).strip() or None, m.group(2).strip() or None
    return who, None


def wants_footage(item):
    """A B-roll item that wants moving pictures of a film, a series or a person (the ladder's fan edits and GIFs)."""
    st = (item.get('subject') or {}).get('type')
    return (item.get('type') == 'broll' and item.get('kind') not in NOT_FOOTAGE
            and st in ('reviewed_film', 'referenced_film', 'person'))


def _film_of(item, film):
    subj = item.get('subject') or {}
    if subj.get('type') == 'reviewed_film':
        return subj.get('title') or (film or {}).get('title'), subj.get('year') or (film or {}).get('year')
    if subj.get('type') == 'referenced_film':
        return subj.get('title'), subj.get('year')
    return None, None


def fan_queries(item):
    """1.2.0: the ladder's searches for fan edits and scene packs: the planner's own ("fan_search"), else made from
    who it shows: a scene -> "<character> <actor> scene pack 4k"; a mood -> "<character> <actor> edit 4k" and
    "<character> cute moments"."""
    if item.get('fan_search'):
        qs = item['fan_search'] if isinstance(item['fan_search'], list) else [item['fan_search']]
        return [q for q in qs if q][:2]
    ch, actor = who_of(item)
    lead = ' '.join(x for x in (ch, actor) if x)
    if not lead:
        return []
    if item.get('clip_kind') == 'scene':
        qs = [f'{lead} scene pack 4k', f'{lead} edit 4k']
    else:
        qs = [f'{lead} edit 4k', f"{ch or actor} {'cute moments' if ch else 'behind the scenes'}"]
    return list(dict.fromkeys(' '.join(q.split()) for q in qs))


def fan_names(item, film):
    """The names a fan edit's title may use for this item: the character, the actor, the film."""
    ch, actor = who_of(item)
    title, year = _film_of(item, film)
    return [(n, y) for n, y in ((ch, None), (actor, None), (title, year)) if n]


def gif_query(item):
    """1.2.0: the GIF search: the planner's own ("gif_search"), else the character (or the actor) and the film."""
    if item.get('gif_search'):
        return item['gif_search']
    ch, actor = who_of(item)
    subj = item.get('subject') or {}
    film = subj.get('title') if subj.get('type') in ('reviewed_film', 'referenced_film') else None
    q = ' '.join(x for x in (ch or actor, film) if x)
    return ' '.join(re.sub(r'[^\w\s\'-]', ' ', q).split()) or None


def tumblr_tags(item):
    """2.1.0 (vision 012 phase 2): the tags to try on Tumblr, as fans write them (a tag is one exact phrase, so the long
    one first, then the character, the actor, the film): at most 3."""
    ch, actor = who_of(item)
    subj = item.get('subject') or {}
    film = subj.get('title') if subj.get('type') in ('reviewed_film', 'referenced_film') else None
    tags = []
    for t in (gif_query(item), ch, actor, film):
        t = ' '.join(re.sub(r"[^\w\s'-]", ' ', str(t or '')).lower().split())
        if t and t not in tags:
            tags.append(t)
    return tags[:3]


_NO_KEY_TOLD = set()


def _no_key_line(name):
    """One line, once, saying how to add a missing key (a source without its key is skipped)."""
    if name not in _NO_KEY_TOLD:
        _NO_KEY_TOLD.add(name)
        print(f'   (no "{name}" key in keys.json: that GIF source is skipped; how to get one: docs/installation.md)', flush=True)


def _gif_score(item, texts, dur, got, source):
    """GIFs ({id, file (an MP4), title, official, ...}) as the judge's candidates, best first by how well their middle
    frame matches the words."""
    from . import moments
    imgs = []
    for g in got:
        img = _still_frame(Path(g['file']))
        if img is not None:
            imgs.append({**g, 'file': str(img), 'video': g['file']})
    out = []
    for im, sc, z in moments.still_scores(imgs, texts or [item.get('what', '')]) if imgs else []:
        length = _length(im['video'])
        out.append({'asset': im['id'], 'title': im['title'], 'official': im['official'], 'video': im['video'],
                    'in': 0.0, 'out': round(min(dur, length), 3), 'shot': [0.0, round(length, 3)], 'at': 0.0,
                    'score': sc, 'z': z, 'gif': True, 'q': {'height': im.get('height')},
                    **({'site': im['site']} if im.get('site') else {}), **({'fan': True} if im.get('fan') else {}), **({'found': True} if im.get('found') else {})})
    return out


def gif_candidates(item, texts, dur, tried, source='giphy'):
    """1.2.0, the ladder's GIF step (the owner: "if you can't find a video on YouTube, search a high quality GIF"):
    the item's GIFs from one source ("giphy", "tumblr" or "klipy", 2.1.0), as looped clips, best first by how well
    their middle frame matches. [] without that source's key (keys.json), or when it has nothing."""
    from . import assets
    q = gif_query(item)
    if not q:
        return []
    if not assets.key_list(source):
        _no_key_line(source)
        return []
    if source == 'tumblr':
        got = []
        for tag in tumblr_tags(item):
            more = [g for g in assets.tumblr(tag, GIF_COUNT - len(got)) if g['id'] not in {x['id'] for x in got}]
            tried.append({'source': 'tumblr', 'query': tag, 'results': len(more)})
            got += more
            if len(got) >= GIF_COUNT:
                break
    elif source == 'klipy':
        got = assets.klipy(q, GIF_COUNT)
        tried.append({'source': 'klipy', 'query': q, 'results': len(got)})
    else:
        got = assets.giphy(q, GIF_COUNT)
        tried.append({'source': 'giphy', 'query': q, 'results': len(got)})
    return _gif_score(item, texts, dur, got, source)


SHORT_PLACE_S = 5.0        # 2.1.0: a place this short or shorter tries GIFs beside the videos


def gifs_alongside(item, dur, need=None):
    """2.1.0 (vision 012, the owner: "a GIF gives you a feel of video while it contains the size of a photo"): a place
    of SHORT_PLACE_S or less, or one that asks for a mood or a reaction, gets GIF candidates in the judge's sheet
    beside the videos, not only after them. An exact scene or event still tries videos first. Settings
    "gif_alongside": false: only after the videos, as before."""
    if not settings().get('gif_alongside', True):
        return False
    kind = (need or {}).get('kind')
    if kind == 'exact' or (not kind and item.get('clip_kind') == 'scene'):
        return False
    return kind == 'mood' or (not kind and item.get('clip_kind') == 'vibe') or dur <= SHORT_PLACE_S


GIF_SOURCES = ('giphy', 'tumblr', 'klipy', 'hunt')      # 2.1.0 (vision 012 phase 2): the sources, in the default order
GIF_ENOUGH = 4                                           # good GIFs (a match above average) that stop the next source


def gif_sources():
    """The GIF sources in the owner's order (settings "broll_gif_sources", default giphy, tumblr, klipy, hunt); a name
    that is not a source is ignored. ["giphy"] is the order before 2.1.0."""
    want = settings().get('broll_gif_sources')
    want = [str(x).strip().lower() for x in want] if isinstance(want, list) else list(GIF_SOURCES)
    return [x for x in dict.fromkeys(want) if x in GIF_SOURCES]


def other_kind_of_source(item, texts, dur, tried, need=None):
    """The search steps' last step: another kind of source, for a place the videos did not fill (the owner: "if you
    can't find a video on YouTube, search a high quality GIF"). The GIF sources in `broll_gif_sources` order: GIPHY,
    Tumblr's fan GIFs, KLIPY (each with its key); each stops the next when the sheet already has GIF_ENOUGH good GIFs.
    "hunt" (the researchers' web search for GIF pages) is a step of its own after the search: `broll --hunt`
    (editkaro/gifhunt.py). Other video sites plug in here in phase 3. -> candidates, best first."""
    out = []
    for src in gif_sources():
        if src == 'hunt':
            break
        out += gif_candidates(item, texts, dur, tried, source=src)
        if sum(1 for c in out if c['z'] > 0) >= GIF_ENOUGH:
            break
    return sorted(out, key=lambda c: -c['z']) if len(out) > 1 else out


def _length(path):
    from .common import probe
    try:
        return float(probe(str(path)).get('duration') or 0) or 12.0
    except Exception:
        return 12.0


def by_quality(cands, reorder=True):
    """1.2.0 (the owner: "do not select a low-quality clip just because its content is relevant"): each found video
    measured once (quality.py), and the right-looking ones in order with a soft, marked or low source a little behind
    (QUALITY_PENALTY) a clean one."""
    from . import assets, quality
    vids = [c for c in cands if not c.get('still') and c.get('video')]
    for c in vids:
        h = None
        if c['asset'].startswith('yt:'):
            try:
                h = assets.best_height(c['asset'][3:])
            except Exception:
                h = None
        try:
            c['q'] = quality.of(c['asset'], c['video'], h)
        except Exception:
            c['q'] = {}

    def worse(c):
        q = c.get('q') or {}
        return bool(q.get('soft') or q.get('mark') or 0 < (q.get('height') or 720) < 720)
    if not reorder:
        return cands
    order = sorted(vids, key=lambda c: -(c['z'] - (QUALITY_PENALTY if worse(c) else 0.0)))
    it = iter(order)
    return [next(it) if (not c.get('still') and c.get('video')) else c for c in cands]


SHEET_SHOWN = 4            # the candidates of an item the judge sees on its sheet
GIVEN_SHOWN = 2            # 1.1.0: of those, up to this many come from the owner's own links (when they match at all)


def _into_top(cands, add, given_ids, shown, keep_others=0):
    """The finds in `add` among the first `shown` candidates: in empty places first, then in the places of the weakest
    other finds (never of the owner's own), best of `add` first; at least `keep_others` other finds stay there. The
    ones put aside follow right after."""
    top, rest = list(cands[:shown]), list(cands[shown:])
    room = max(0, shown - len(top))
    top += add[:room]
    add = add[room:]
    others = [i for i, c in enumerate(top) if c['asset'] not in given_ids]
    n = min(len(add), max(0, len(others) - keep_others))
    slots = sorted(others[len(others) - n:]) if n else []
    bumped = [top[i] for i in slots]
    for i, e in zip(slots, add):
        top[i] = e
    return top + add[n:] + bumped + rest


def with_given(cands, mine, given_ids, shown=SHEET_SHOWN, want=GIVEN_SHOWN):
    """1.1.0: the candidates with at least `want` of the owner's links' best moments among the first `shown`."""
    from .moments import APART
    n_mine = sum(1 for c in cands[:shown] if c['asset'] in given_ids)
    extra = [c for c in mine if not any(c['asset'] == d['asset'] and abs(c['at'] - d['at']) < APART for d in cands)]
    return _into_top(cands, extra[:max(0, want - n_mine)], given_ids, shown)


def given_first(cands, given_ids, mine=(), shown=SHEET_SHOWN):
    """2.1.0, "your links first": every one of the owner's links (its best find, or its best moment in `mine` when it
    has none among the candidates) is among the first `shown`, so the judge always sees it (it may still say the link
    doesn't show the moment). At most shown-1 places go to his links: one other find stays to compare with. A link
    nothing was found in has nothing to show. Run last, so no step before it can push a link out."""
    cands = list(cands)
    best = {}                                            # each given link: its best candidate, in the order they came
    for c in cands:
        if c['asset'] in given_ids and c['asset'] not in best:
            best[c['asset']] = c
    for c in mine:
        if c['asset'] in given_ids and c['asset'] not in best:
            best[c['asset']] = c
    want = list(best.values())[:max(1, shown - 1)]
    keep = {id(c) for c in want}
    top, rest = cands[:shown], cands[shown:]
    for c in want:
        if any(c is t for t in top):
            continue
        rest = [r for r in rest if r is not c]
        if len(top) < shown:
            top.append(c)
            continue
        slot = next((i for i in range(len(top) - 1, -1, -1) if id(top[i]) not in keep), None)
        if slot is not None:
            rest.insert(0, top[slot])
            top[slot] = c
    return top + rest


def reference_links(item, project):
    """2.1.0: the links in project.json "references" meant for this place: a reference's "for" (a person, a film, a
    character; "Hanuman (Dara Singh)" also matches by "Hanuman" or "Dara Singh") must appear, as whole words, in the
    item's subject (who, title); an item without a named subject is matched on its `what` and `look_for`. Whole words
    only: "Ram" never matches "Ramayan"."""
    subj = item.get('subject') or {}
    named = [str(subj.get(k) or '') for k in ('who', 'title')]
    texts = [t for t in named if t.strip()] or \
        [str(item.get('what') or '')] + [str(t) for t in item.get('look_for') or []]
    hay = ' ' + re.sub(r'[^\w]+', ' ', ' '.join(texts).lower()) + ' '
    out = []
    for r in (project or {}).get('references') or []:
        r = r if isinstance(r, dict) else {'url': r}
        url, who = r.get('url'), str(r.get('for') or '').strip()
        if url and r.get('place'):                      # EK-025: pasted at one beat of the storyboard: that place only
            if r['place'] == item.get('id') and url not in out:
                out.append(url)
            continue
        if not url or not who or who.lower() == 'general':
            continue
        names = {who} | set(re.findall(r'[^()]+', who)) if '(' in who else {who}
        for nm in names:
            nm = ' ' + re.sub(r'[^\w]+', ' ', nm.lower()).strip() + ' '
            if nm.strip() and nm in hay:
                if url not in out:
                    out.append(url)
                break
    return out


def effective_sources(item, project):
    """2.1.0: the item's own "sources" (the planner's) plus the references meant for it, the owner's links first."""
    own = item.get('sources') or []
    own = [own] if isinstance(own, str) else list(own)
    ref = [u for u in reference_links(item, project) if u not in own]
    return (own + ref) or None


def with_given_pictures(cands, given_pics, given_ids, shown=SHEET_SHOWN):
    """1.1.0: the owner's pictures among the first `shown` too (never in the places of his own videos), keeping at least
    one other find there to compare with."""
    return _into_top(cands, list(given_pics), given_ids, shown, keep_others=1)


def search_gif(item):
    """GIF slots: files of the slot's emotion in your meme folder, best first (the judge decides)."""
    from . import assets, moments
    files = assets.meme_files().get(str(item.get('emotion', '')).lower(), [])
    if not files:
        tried = [{'source': 'meme_folder', 'query': item.get('emotion'), 'results': 0}]
        q = item.get('gif_search') or ' '.join(x for x in (item.get('emotion'), 'reaction') if x)
        gifs = gif_candidates({**item, 'gif_search': q}, [item.get('describe', '')], float(item.get('dur', 1.5)), tried)
        for k, c in enumerate(gifs[:4], 1):                 # 1.2.0: GIPHY when the folder has none of this feeling
            c['c'] = f'M{k}'
        return {'status': 'weak' if gifs else 'none', 'tried': tried, 'candidates': gifs[:4],
                'suggest': gifs[0]['c'] if gifs else None}
    imgs = []
    for p in files:
        img = _still_frame(p)
        if img is not None:
            imgs.append({'id': f'mine:{p.parent.name}/{p.name}', 'file': str(img), 'title': p.name, 'path': str(p)})
    ranked = moments.still_scores(imgs, [item.get('describe', '')])
    cands = [{'c': f'M{k}', 'asset': im['id'], 'title': im['title'], 'official': False, 'still': True, 'file': im['file'],
              'path': im['path'], 'score': sc, 'z': z, 'mine': True} for k, (im, sc, z) in enumerate(ranked[:4], 1)]
    return {'status': 'weak' if cands else 'none', 'tried': [{'source': 'meme_folder', 'query': item.get('emotion'),
                                                             'results': len(files)}], 'candidates': cands,
            'suggest': cands[0]['c'] if cands else None}


def _still_frame(path):
    """A picture of a meme file (its middle frame for a GIF or video), cached as a JPG."""
    import subprocess
    from . import assets
    out = assets.library() / 'mine' / (re.sub(r'[^A-Za-z0-9._-]', '_', f'{path.parent.name}-{path.stem}') + '.jpg')
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-frames:v', '1', str(out)])
    else:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.5', '-i', str(path), '-frames:v', '1', str(out)])
    return out if r.returncode == 0 and out.exists() else None


def search_all(pdir, quiet=False, again=None, thorough=True):
    """Search every item not searched yet (an interrupted search goes on where it stopped; an item whose `what` the
    plan changed is searched again). again: item ids to search again anyway, or 'all'. thorough: the places in `again`
    look at every video they find, also with a clear match (False: their first time on the internet)."""
    plan, problems = check_plan(pdir, quiet=True)
    if problems:
        die('the plan has problems: python run.py broll ' + pdir.name + ' --check')
    backup_library()                                     # 010: a copy before the search changes the library
    library_size_note()
    film = film_of(plan, load_json(pdir / 'project.json', {}))
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    todo = [it for it in plan['items'] if it.get('type') not in ('keep_face', 'proof', 'map') and not it.get('dropped') and it.get('stream') is None]
    from . import oldsources
    history = oldsources.told_years(pdir) if oldsources.on(pdir) else None      # EK-032: a documentary: old pictures first
    project = load_json(pdir / 'project.json', {}) or {}
    for it in todo:                  # 2.1.0: his references reach every place of that person (not saved in plan.json)
        it['sources'] = effective_sources(it, project) or it.get('sources')
        if not it['sources']:
            it.pop('sources', None)
    new_links = links_news(todo, finds)
    if new_links and not quiet:
        print('-> ' + new_links)
    redo = {it['id'] for it in todo} if again == 'all' else set(again or [])
    named = set(again or []) if thorough and again != 'all' else set()      # EK-017 phase 2: every video looked at
    by_id = your_files(pdir)['by_id']
    redo |= {i for i in by_id if i in finds and not (finds[i]['candidates'] and finds[i]['candidates'][0].get('yours'))}
    # 1.5.0, the researcher: its answers steer the search, and each subject's pool (its links, its searches, the
    # library's mapped sources) is gathered once and mapped (Gemini when on)
    from . import assets, downloads, estimate, fresh, research, youtube
    how = research.mode(pdir)
    if how == 'library':                                 # EK-048: no researchers: code's own answers (the library first)
        from . import libraryfirst
        libraryfirst.without_researchers(pdir)
    answers = research.load(pdir) if how != 'quick' else {}
    if how == 'deep' and not answers and list(research.rdir(pdir).glob('research-*.txt')) and not quiet:
        print(f'-> the researchers\' answers are missing: the plain search (python run.py broll {pdir.name} --research --check)')
    ext = research.extras(pdir) if answers else {}
    subs = {g['key']: g for g in research.subjects(pdir)} if answers else {}
    pools, taken, light = {}, {}, research.playful(pdir)
    from . import libraryfirst
    snap, only, expanded = None, set(), {}
    if answers and libraryfirst.on():            # 2.1.0 (010 phase 3): the library first
        libraryfirst.record_subjects(pdir, ask=False)      # (its new titles were asked for with the research)
        libraryfirst.keep_answers(pdir)
        snap = libraryfirst.Snapshot(pdir.name)
        only = libraryfirst.library_only_ids(pdir)
        fresh.at_search(pdir, todo, finds, snap, only, quiet)       # EK-024: newer official footage, once a video

    def pool_of(key):
        if key not in pools:
            notes, m = [], youtube.mark()
            if not quiet:
                print(f'-> the pool of {subs[key]["show"]}', flush=True)
            videos, pictures = research.gather(pdir, subs[key], answers[key], film, notes, quiet, snap=snap)
            research.map_pool(pdir, subs[key], videos, quiet)
            pools[key] = {'videos': videos, 'pictures': pictures, 'tried': notes, 'refused': youtube.since(m)}
        return pools[key]

    def pools_ahead(n):
        """EK-017 phase 2: the first links of the next subjects are fetched while this place's pictures are looked at."""
        keys = [ext[i]['subject'] for i in (x['id'] for x in todo[n:] if x['type'] != 'gif_slot')
                if i in new and i not in files | quick and i in ext]
        for key in [k for k in dict.fromkeys(keys) if k not in pools][:SUBJECTS_AHEAD + 1]:
            downloads.start(assets.link_jobs(research.first_links(subs[key], answers[key])), 'next')

    def yours(it):
        return own_file(pdir, it, by_id)

    def search_place(it):
        """One place searched, its find saved. EK-017: 'refused': what YouTube refused for it (its pool's too): the search
        tries those again at its end, and the next search too."""
        m, before = youtube.mark(), finds.get(it['id']) or {}
        x, extra, gone = ext.get(it['id']), None, None
        if yours(it):
            c = your_candidate(yours(it), float(it.get('dur', 3.0)), float(it.get('mine_from') or 0))
            f = {'status': 'strong', 'tried': [{'source': 'your file', 'query': yours(it).name, 'results': 1}],
                 'candidates': [c], 'suggest': 'yours', 'loose': False}
        else:
            if x and it['type'] != 'gif_slot':
                pl = pool_of(x['subject'])
                extra = {'pool': pl['videos'], 'pictures': pl['pictures'], 'fan_search': x['fan_search'],
                         'gif_search': x['gif_search'], 'look_for': x['look_for'], 'need': x.get('need'),
                         'names': subs[x['subject']]['names'], 'site': x.get('site'),
                         'playful': light, 'taken': taken.setdefault(x['subject'], set())}
                if snap:
                    names_x, films_x = expanded.setdefault(x['subject'], snap.names_for(subs[x['subject']]))
                    riv = snap.rivals(subs[x['subject']])
                    extra.update(snapshot=snap, lib_names=names_x, films=films_x, rivals=riv, is_low=snap.is_low,
                                 adjust=libraryfirst.adjuster(snap, names_x, films_x, riv))
                    top, gone = snap.rank(it, names_x, films_x, light, set(), rivals=riv)
                    best, extra['low'] = libraryfirst.best_and_low(snap, it, top)   # EK-018: only a low-quality one fits
                    if not best and not extra['low']:
                        extra['low'] = snap.low_link(it, names_x, films_x)          # EK-024: his low link of this person
                    if it['id'] in only and it['id'] not in redo and not before.get('library_turned_down'):
                        extra.update(library_only=True, names=names_x)
            f = search_gif(it) if it['type'] == 'gif_slot' else \
                search_item(it, film, extra, project=pdir.name, thorough=it['id'] in named,
                            **({'history': history} if history is not None else {}))
            if extra and snap:
                if gone:                        # a place's library source that is gone from the internet: never offered; its
                    f['library_gone'] = gone    # place is searched, and the source that replaces it is recorded (--place)
                if extra['low']:                # EK-018: the same for a low-quality one (lowquality.better_found)
                    lm = extra['low']
                    f['library_low'] = {**{k: lm[k] for k in ('asset', 'title', 'a', 'b')}, 'what': lm['s']['what'],
                                        'why': lm['low']}
                titled = [v['asset'] for v in extra['pool'] if v.get('by_title') and it['id'] in v['for']]
                if titled:
                    f['library_titles'] = titled
            if extra:
                f['research'], f['subject'] = x['stamp'], x['subject']
                f['tried'] = [{'source': 'the researcher\'s pool', 'query': subs[x['subject']]['show'],
                               'results': len(pools[x['subject']]['videos'])}] + f['tried']
        f['what'], f['mine'] = it.get('what'), it.get('mine')
        if it.get('sources'):
            f['sources'] = it['sources']
        if it.get('fresh'):
            f['fresh'] = it['fresh']
        if before.get('library_turned_down'):               # the judges turned its library moments down: it stays
            f['library_turned_down'] = True                 # a place for the internet
        waits = youtube.since(m) + (pools[x['subject']]['refused'] if extra and not f.get('library_only') else [])
        waits = [k for k in dict.fromkeys(waits) if k in youtube.line()]
        if waits:
            f['refused'] = waits
        finds[it['id']] = f
        save_json(pdir / 'broll' / 'finds.json', finds)
        from . import queries                              # 2.1.0 (011 phase 5): the searches of this place, remembered
        queries.record_place(pdir, it['id'], f)
        if not quiet:
            best = f['candidates'][0] if f['candidates'] else None
            print(f"   {f['status']}" + (f": {best['title'][:60]} z {best['z']}" if best else ''), flush=True)

    def waiting():
        """{what YouTube refused: why}, from this search and the ones before it."""
        now = youtube.line()
        return {k: now.get(k, 'refused') for it in todo for k in (finds.get(it['id']) or {}).get('refused') or []}

    def videos_waiting():
        return sum(1 for k in waiting() if not k.startswith('search: '))

    def the_line():
        """EK-017: what YouTube refused is tried again, and the places that wanted what came are searched again (their
        subjects' pools gathered again: everything on disk is found there). -> False: nothing could be tried."""
        line = waiting()
        if not quiet:
            n = videos_waiting()
            print(f'-> the end of the line: {n} video{"s" if n != 1 else ""} YouTube refused, tried again', flush=True)
        got = set(downloads.try_again(assets.search_copy, line, quiet))
        places = [it for it in todo if got & set((finds.get(it['id']) or {}).get('refused') or [])]
        for it in places:
            key = (ext.get(it['id']) or {}).get('subject')
            if key in pools and got & set(pools[key]['refused']):
                del pools[key]
            if key in taken:                    # (its own moments are free again for it)
                taken[key] -= {(c['asset'], c['at']) for c in finds[it['id']].get('candidates') or [] if c.get('mapped')}
        for it in places:
            if not quiet:
                print(f"-> again: {it['id']} {it.get('what') or it.get('describe')}", flush=True)
            search_place(it)
            searched.add(it['id'])
        return bool(got)

    new, quick, files = _work(pdir, todo, finds, ext, redo, only)
    changed, searched = bool(new), set()
    run = estimate.Running(len(new - files) - len(quick), len(quick))
    if not quiet and new - files:
        said = youtube.look_at_login()
        print('\n'.join([estimate.first_line(run.places, run.quick, run.s)] + ([said] if said else [])), flush=True)
    assets.keep_searches(True)
    try:
        with downloads.beside():                            # EK-017 phase 2: videos come while pictures are looked at
            for n, it in enumerate(todo, 1):
                if youtube.new_login():
                    youtube.wake()
                if youtube.woken() and waiting():           # EK-017: a new login file: the line first, then on
                    the_line()
                if it['id'] not in new:
                    continue
                searched.add(it['id'])
                if not quiet:
                    print(f"-> {n}/{len(todo)} {it['id']} {it.get('what') or it.get('describe')}", flush=True)
                pools_ahead(n - 1)
                search_place(it)
                if it['id'] not in files and run.place(it['id'] in quick) and not quiet:
                    print(run.line(videos_waiting()), flush=True)
        for _ in range(LINE_ROUNDS):
            if not waiting() or not (the_line() or youtube.resting()):      # (nothing came and nothing to wait for)
                break
    finally:
        assets.keep_searches(False)
    changed = changed or bool(searched)
    if new - files:
        said = run.finish()
        if not quiet:
            print(said, flush=True)
    from . import linknames                                 # EK-024: his links keep the name he gave them for
    linknames.keep_all(pdir, todo, project)
    left = waiting()                                        # (still refused: kept in finds.json for the next search)
    if left and not quiet:
        print(line_left(left, [it['id'] for it in todo if (finds.get(it['id']) or {}).get('refused')], pdir.name), flush=True)
    if answers:
        if snap:                                            # EK-024: the same shots found in an official video, the climb
            fresh.after_search(pdir, todo, finds, pools, snap, searched, quiet)
        whole_sources(pdir, finds, pools, subs, answers, snap.low if snap else {})
        save_json(pdir / 'broll' / 'finds.json', finds)
        from . import librarytree                           # EK-023: the videos this search brought get their branch
        librarytree.keep_up()
        if not quiet:
            print(research.report_line(pdir))
    if not changed and judge_files(pdir, 'txt'):
        if not quiet:
            print('-> nothing new to search: the sheets and the judges\' answers stay. '
                  f'(To search again: python run.py broll {pdir.name} --again, or --again P6,P8)')
        return finds
    sheets(pdir, plan, finds, searched)
    return finds


SUBJECTS_AHEAD = 2          # EK-017 phase 2: the pools of this many next subjects are fetched ahead (their links only)
LINE_ROUNDS = 3             # EK-017: at the end, what YouTube refused is tried this many times (its rest before each)


def _to_search(it, f, ext, redo):
    """Does this place need the search: it has no find yet, or its plan, file, links or research changed since."""
    return not (f and f.get('what') == it.get('what') and f.get('mine') == it.get('mine')
                and f.get('research') == (ext.get(it['id']) or {}).get('stamp')
                and (f.get('sources') or None) == (it.get('sources') or None) and it['id'] not in redo
                and set(it.get('fresh') or ()) <= set(f.get('fresh') or ()))         # (EK-024: "fresh footage" found more)


def _work(pdir, todo, finds, ext, redo, only):
    """({the places the search will search}, {the ones of them that need no video from the internet: a GIF, a place the
    library covers}, {the ones with your own file: a moment each, no part of the estimate})."""
    new = {it['id'] for it in todo if _to_search(it, finds.get(it['id']), ext, redo)}
    by_id = your_files(pdir)['by_id']
    files = {it['id'] for it in todo if it['id'] in new and (
        it['id'] in by_id or (it.get('mine') and (pdir / YOURS / str(it['mine'])).exists()))}
    quick = {it['id'] for it in todo if it['id'] in new - files and (
        it.get('type') == 'gif_slot'
        or (it['id'] in only and it['id'] not in redo and not (finds.get(it['id']) or {}).get('library_turned_down')))}
    return new, quick, files


def search_time(pdir, plan):
    """EK-017: the line `--steps` prints: how long the search would take now (nothing is searched)."""
    from . import estimate, libraryfirst, research
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    deep = research.mode(pdir) != 'quick' and bool(research.load(pdir))
    project = load_json(pdir / 'project.json', {}) or {}
    todo = []
    for it in plan['items']:
        if it.get('type') not in ('keep_face', 'proof', 'map') and not it.get('dropped') and it.get('stream') is None:
            links = effective_sources(it, project) or it.get('sources')
            todo.append({**it, 'sources': links} if links else {k: v for k, v in it.items() if k != 'sources'})
    covered = deep and libraryfirst.on() and (research.rdir(pdir) / libraryfirst.COVER_FILE).exists()
    new, quick, files = _work(pdir, todo, finds, research.extras(pdir) if deep else {}, set(),
                              libraryfirst.library_only_ids(pdir) if covered else set())
    if not new - files:
        return '-> the search: every place is searched already'
    return estimate.first_line(len(new - files) - len(quick), len(quick))


def line_left(left, places, name):
    """EK-017: what YouTube still refuses at the end of a search, and what to do about it."""
    from . import youtube
    vids = [k for k in left if not k.startswith('search: ')]
    age = [k for k in vids if left[k] == 'age']
    out = [f'-> YouTube still refuses {len(vids)} video{"s" if len(vids) != 1 else ""} for {len(places)} place'
           f'{"s" if len(places) != 1 else ""} ({", ".join(places)}). None is written off: python run.py broll {name} tries '
           'just these again (in an hour, or right after a new login file). What was found for these places without them stays.']
    if age:
        out.append(f'   {len(age)} of them play only with a login (YouTube\'s age check).')
    if youtube.login() is None:
        out.append('   How to make a new login file (about 2 minutes): python run.py login')
    return '\n'.join(out)


def links_news(items, finds):
    """2.1.0: a line saying which places are searched again because a link of his is new or changed ("a new link for
    Hanuman: 3 places searched again"), or ''. An item's links are compared with the ones its last search used."""
    again = [it for it in items if it['id'] in finds and (finds[it['id']].get('sources') or None)
             != (it.get('sources') or None)]
    if not again:
        return ''
    who = []
    for it in again:
        s = it.get('subject') or {}
        w = (re.sub(r'\s*\(.*', '', str(s.get('who') or '')).strip() or s.get('title') or it['id'])
        if w not in who:
            who.append(w)
    n = len(again)
    return (f"a new link for {', '.join(who)}: {n} place{'s' if n != 1 else ''} searched again "
            f"({', '.join(it['id'] for it in again)})")


def whole_sources(pdir, finds, pools, subs, answers, low=None):
    """1.5.0: every place of a researched subject gets the pool's sources as candidates W<n> (a number kept for good
    in broll/research/pools.json, so a judge's "W3" always means the same source): the judges look through the
    unmapped ones whole and may pick from any of them. Pools not gathered in this run come from pools.json. low
    (EK-018): {asset: why} of the library's low-quality sources: they come last, marked."""
    from . import fresh, research
    path = research.rdir(pdir) / 'pools.json'
    saved, newer = load_json(path, {}) or {}, fresh.marks(pdir)
    reg = saved.get('_w') or {}
    out = {'_w': reg}
    for key, g in subs.items():
        if key not in answers:
            continue
        if key in pools:
            videos = pools[key]['videos']
        else:
            videos = [v for v in (research.library_source(a) for a in (saved.get(key) or {}).get('videos') or []) if v]
        lib_ids = {v['asset'] for v in videos if v.get('library')}
        out[key] = {'videos': [v['asset'] for v in videos],
                    'pictures': [p['id'] for p in (pools.get(key) or {}).get('pictures') or []]
                    or (saved.get(key) or {}).get('pictures') or []}
        ws = []
        for v in videos:
            if v.get('gif') or str(v['asset']).startswith(('giphy:', 'tumblr:', 'klipy:')):
                continue
            w = reg.setdefault(v['asset'], f'W{len(reg) + 1}')
            n = research.source_length(v)
            ws.append({'c': w, 'asset': v['asset'], 'title': v.get('title'), 'official': bool(v.get('official')),
                       'video': v['video'], 'in': 0.0, 'out': round(min(3.0, n), 3), 'shot': [0.0, round(n, 3)],
                       'at': 0.0, 'z': 0.0, 'whole': True, 'found': True, **({'given': True} if v.get('given') else {}),
                       **({'low': low[v['asset']]} if v.get('library') and low and v['asset'] in low else {})})
        ws.sort(key=lambda w: bool(w.get('low')))
        for it in g['items']:
            f = finds.get(it['id'])
            if not f or (f.get('candidates') and f['candidates'][0].get('yours')):
                continue
            f['subject'] = key
            new_here = {a for a, m in newer.items() if it['id'] in m['for']}               # EK-024: and its newer videos
            mine = [{**w, 'fresh': fresh.words(newer[w['asset']])} if w['asset'] in new_here else w for w in ws
                    if not f.get('library_only') or w['asset'] in lib_ids | new_here]      # (library first: its sources only)
            f['candidates'] = [c for c in f.get('candidates') or [] if not c.get('whole')] + \
                [{**w, 'out': round(min(float(it.get('dur', 3.0)), w['shot'][1]), 3)} for w in mine]
    save_json(path, out)
    return out


# ---------------------------------------------------------------- contact sheets for the judge

TW, TH = 192, 108          # one thumbnail
CW = 2 * TW + 8            # one candidate: its start and its end


def _frame(cand, t):
    import cv2
    from .common import imread, open_video
    if cand.get('still'):
        img = imread(cand['file'])
    else:
        cap = open_video(cand['video'])
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
        ok, img = cap.read()
        cap.release()
        img = img if ok else None
    if img is None:
        return np.zeros((TH, TW, 3), np.uint8)
    h, w = img.shape[:2]
    s = min(TW / w, TH / h)
    small = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    out = np.zeros((TH, TW, 3), np.uint8)
    y, x = (TH - small.shape[0]) // 2, (TW - small.shape[1]) // 2
    out[y:y + small.shape[0], x:x + small.shape[1]] = small
    return out


def _label(img, text, color=(0, 255, 255)):
    import cv2
    bar = np.zeros((18, img.shape[1], 3), np.uint8)
    cv2.putText(bar, text.encode('ascii', 'replace').decode()[:60], (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1)
    return np.vstack([bar, img])


def stretch(c, want):
    """1.1.2: the stretch of a candidate the clip would play when it must last `want` seconds, longer than the matched
    moment: around that moment. -> (start, end) or None (a picture, or the moment is long enough)."""
    if c.get('still') or not want or want <= c.get('out', 0.0) - c.get('in', 0.0) + 0.5:
        return None
    s0 = max(0.0, (c.get('in', 0.0) + c.get('out', 0.0)) / 2 - want / 2)
    return round(s0, 2), round(s0 + want, 2)


def _how(c):
    return 'map' if c.get('mapped') else f"z{c['z']:.1f}"


def _cand_cell(c, want=None):
    """Its first and last frame; a clip that must play longer than the matched moment (1.1.2): four frames across
    the whole stretch it would play, so the judge sees every part of it."""
    gap = np.zeros((TH, 8, 3), np.uint8)
    run = stretch(c, want)
    if run:
        s0, s1 = run
        f = [_label(_frame(c, s0 + (s1 - s0) * k / 3 + (0.05 if k == 0 else -0.05 if k == 3 else 0)),
                    f"{s0 + (s1 - s0) * k / 3:.1f}", (200, 200, 200)) for k in range(4)]
        sep = np.zeros((f[0].shape[0], 8, 3), np.uint8)
        grid = np.vstack([np.hstack([f[0], sep, f[1]]), np.hstack([f[2], sep, f[3]])])
        return _label(grid, f"{c['c']} {'OFF' if c.get('official') else 'unoff'} {_how(c)} {s0:.1f}-{s1:.1f}")
    a = _frame(c, c.get('in', 0.0) + 0.05)
    b = _frame(c, c.get('out', 0.0) - 0.05) if not c.get('still') else np.zeros_like(a)
    pair = np.hstack([a, gap, b])
    tag = f"{c['c']} {'OFF' if c.get('official') else 'unoff'} {_how(c)}" + \
          (f" @{c['in']:.1f}" if not c.get('still') else ' picture')
    return _label(pair, tag)


JUDGE_FILE = re.compile(r'judge-(look-)?\d+(-kept)?')


def judge_files(pdir, ext):
    """The judges' files EditKaro made or asked for (judge-NN, judge-look-NN, judge-00-kept), sorted. Any other judge-*
    file in broll/ (your notes) is never read as an answer and never deleted (EK-020)."""
    return sorted(p for p in (Path(pdir) / 'broll').glob(f'judge-*.{ext}') if JUDGE_FILE.fullmatch(p.stem))


def lay_answers(out, d, only=None):
    """d's answers laid over out's: a later answer about an item wins (1.2.0: --look); 2.1.0: inside one file too,
    its last answer about an item. only: keep the answers about these items alone."""
    keep = (lambda i: True) if only is None else (lambda i: i in only)   # noqa: E731
    q = d.get('quick_check') or {}
    picks = list({p.get('item'): p for p in d.get('picks', []) if keep(p.get('item'))}.values())
    ok = [i for i in q.get('ok', []) if keep(i)]
    rej = [r for r in q.get('reject', []) if keep(r.get('item'))]
    new = {p.get('item') for p in picks} | set(ok) | {r.get('item') for r in rej}
    out['picks'] = [p for p in out['picks'] if p.get('item') not in new] + picks
    out['quick_check']['ok'] = [i for i in out['quick_check']['ok'] if i not in new] + ok
    out['quick_check']['reject'] = [r for r in out['quick_check']['reject'] if r.get('item') not in new] + rej
    return out


def kept_answers(pdir, keep_ids):
    """1.1.0: the judges' answers about items that were not searched again (their candidates keep their numbers).
    2.1.0: each item's last answer only (a judge's look again, a fix after the critic), as picks.json has it."""
    files = judge_files(pdir, 'json')
    srcs = [load_json(f) or {} for f in files] or [load_json(pdir / 'picks.json', {}) or {}]
    out = {'picks': [], 'quick_check': {'ok': [], 'reject': []},
           'notes': 'kept from the judges before: these items were not searched again'}
    for d in srcs:
        lay_answers(out, d, keep_ids)
    return out


def look_of(it, f=None):
    """EK-019: the look a place asks for ("clean-shaven"), or ''."""
    return str((it.get('need') or {}).get('look') or ((f or {}).get('need') or {}).get('look') or '')


def _choose_block(iid, it, f, ix, d, shown_w=None):
    """One item on a judge's sheet: (its row of candidates as a picture, its lines for judge-NN.txt). 1.2.0: an exact
    scene not clearly found also gets the whole of its best official (or linked) source, every shot (look_harder)."""
    import cv2
    from . import oldsources
    want = float(it.get('dur', 0) or 0)
    shown = [c for c in f['candidates'] if not c.get('whole')][:SHEET_SHOWN]   # 1.5.0: a W source: its own sheets
    cells = [_cand_cell(c, want) for c in shown] or [np.zeros((TH + 24, CW, 3), np.uint8)]
    tall = max(x.shape[0] for x in cells)            # a long clip's four frames next to a short one's two
    cells = [np.vstack([x, np.zeros((tall - x.shape[0], x.shape[1], 3), np.uint8)]) for x in cells]
    while len(cells) < 4:
        cells.append(np.zeros_like(cells[0]))
    row = np.hstack([np.hstack([c, np.zeros((c.shape[0], 6, 3), np.uint8)]) for c in cells])
    head = np.zeros((22, row.shape[1], 3), np.uint8)
    cv2.putText(head, f"{iid} at {fmt_ts(it.get('at', 0))} {float(it.get('dur', 0)):.1f}s".encode('ascii', 'replace').decode(),
                (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    block = np.vstack([head, row, np.zeros((8, row.shape[1], 3), np.uint8)])
    say = (it.get('anchor') or {}).get('say', '')
    until = (it.get('until') or {}).get('say')
    lines = [f"ITEM {iid} at {fmt_ts(it.get('at', 0))}, {float(it.get('dur', 0)):.1f} s: {it.get('what') or it.get('describe')}"
             f"\n  also ok: {it.get('also_ok') or 'only the exact moment'}; you say: \"{say}\""
             + (f' ... "{until}" (the clip lasts until these words: give in/out about {want:.1f} s apart, '
                'every frame between them showing it; the sheet shows four frames across that stretch)'
                if until else '')
             + ('; (matched on the looser description)' if f.get('loose') else '')]
    look = look_of(it, f)
    if look:                                    # EK-019: he names a look: the picture shows that look
        lines.append(f'  THE LOOK: {look}. He names it: only a picture that shows it will do (the same person in another look '
                     'is wrong)')
    for c in shown:
        run = stretch(c, want)
        where = oldsources.judge_words(c) if c.get('still') else f"{fmt_ts(c['in'])}-{fmt_ts(c['out'])} (shot {fmt_ts(c['shot'][0])}-{fmt_ts(c['shot'][1])})" + \
            (f", frames shown {run[0]:.1f}-{run[1]:.1f} s" if run else '')
        how = f"the map says: {c['mapped']}" if c.get('mapped') else f"z {c['z']}"
        lines.append(f"  {c['c']} {_source_kind(c)}: {c.get('title')} | {where} | {how}{_quality(c, ix)}"
                     + (' | the library only has a clip filmed in a cinema: this picture may stand in for it' if c.get('instead') else ''))
    ws = [c['c'] for c in f['candidates'] if c.get('whole') and c['c'] in (shown_w or ())]
    if ws:
        lines.append(f"  ALSO: {', '.join(ws)} (the subject's sources: see SUBJECT and WHOLE above)")
    named = [c for c in f['candidates'] if c.get('whole') and c['asset'] in (f.get('library_titles') or ())]
    if named:                                   # EK-018: it may be in the library already, under its title
        lines.append('  IN YOUR LIBRARY, by title (the moment may be in it): '
                     + ', '.join(f"{c['c']} \"{str(c.get('title'))[:60]}\"" for c in named[:3]))
    if not shown and not ws:
        lines.append('  (nothing to show)')
    for c, tiles in look_harder(it, f):
        files = whole_sheet(c, tiles, d, f"W-{iid}-{c['c']}")
        lines.append(f"  WHOLE {c['c']}: every shot of \"{c.get('title')}\" ({_source_kind(c)}), in order, each frame "
                     'labelled with its seconds (start-end): ' + ', '.join(f'broll/sheets/{x}' for x in files)
                     + f". The moment may be anywhere in it: if you see it, pick {c['c']} with in/out in those seconds.")
    return block, lines


WHOLE_MAX_S = 330.0        # 1.2.0, look harder (the trailer lesson): a source this long or shorter can be shown whole
WHOLE_COLS, WHOLE_ROWS = 8, 10
WHOLE_STEP = 3.0           # ... a long shot: a frame every this many seconds
WTW, WTH = 160, 90         # ... one frame


def whole_tiles(c, max_s=None):
    """[(start, end)] of every shot of a candidate's whole source (a long shot in steps), or None when the source is
    longer than max_s (WHOLE_MAX_S) or its shots aren't known."""
    from . import assets, library
    max_s = WHOLE_MAX_S if max_s is None else max_s
    a = assets.asset(c.get('asset'))
    shots = library.shots(c['asset']) if a.get('folder') else []      # 010: kept in the library's database
    if not shots or shots[-1][1] > max_s:
        return None
    out = []
    for s0, s1 in shots:
        n = max(1, int((s1 - s0) // WHOLE_STEP)) if s1 - s0 > WHOLE_STEP + 1 else 1
        step = (s1 - s0) / n
        out += [(round(s0 + k * step, 1), round(s0 + (k + 1) * step, 1)) for k in range(n)]
    return out


def look_harder(it, f):
    """1.2.0, the trailer lesson (the owner knew a moment was in a trailer; the matching missed it until every
    shot of that trailer was looked at): [(candidate, tiles)] whose whole source the judge sees, for an
    exact scene not clearly found (or asked for: broll --look): the owner's links first, then official videos, at most
    WHOLE_MAX_S long; 1 source (2 for a must-have). [] for a mood clip ("clip_kind": "vibe"). EK-017 phase 2: the scene
    known by its title and fetched alone comes right after his links, official or not."""
    unclear = f.get('status') != 'strong' or f.get('loose')
    if not (it.get('look') or unclear) or it.get('clip_kind') == 'vibe' or not wants_footage(it):
        return []
    out, seen = [], set()
    for c in sorted(f.get('candidates') or [], key=lambda c: (not c.get('given'), not c.get('scene'))):
        if (c.get('still') or c.get('gif') or c.get('whole') or not c.get('video') or c['asset'] in seen
                or not (c.get('official') or c.get('given') or c.get('scene'))):
            continue
        tiles = whole_tiles(c)
        if tiles:
            seen.add(c['asset'])
            out.append((c, tiles))
        if len(out) >= (2 if it.get('priority') == 1 else 1):
            break
    return out


def whole_sheet(c, tiles, d, stem):
    """The whole-source sheets of one candidate (WHOLE_COLS x WHOLE_ROWS frames each, labelled with their seconds)
    -> [file names]."""
    import cv2
    from .common import imwrite
    names, per = [], WHOLE_COLS * WHOLE_ROWS
    for k in range(0, len(tiles), per):
        cells = [_label(cv2.resize(_frame(c, (a + b) / 2), (WTW, WTH), interpolation=cv2.INTER_AREA), f'{a:.1f}-{b:.1f}')
                 for a, b in tiles[k:k + per]]
        while len(cells) % WHOLE_COLS:
            cells.append(np.zeros_like(cells[0]))
        grid = np.vstack([np.hstack(cells[j:j + WHOLE_COLS]) for j in range(0, len(cells), WHOLE_COLS)])
        name = f'{stem}-{k // per + 1}.jpg'
        imwrite(d / name, grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
        names.append(name)
    return names


def look_again(pdir, ids):
    """1.2.0: broll --look P14: these items' sheets again with the whole of their best official or linked source, every
    shot (even when a match looked clear), for the judges: broll/judge-look-NN.txt. No new search; the other answers
    stay, and the new answers about these items win."""
    import cv2
    from .assets import index as asset_index
    from .common import imwrite
    plan = load_json(pdir / 'plan.json') or {}
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    items = {it['id']: it for it in plan.get('items', [])}
    d = pdir / 'broll' / 'sheets'
    d.mkdir(parents=True, exist_ok=True)
    n = 1
    while (pdir / 'broll' / f'judge-look-{n:02d}.txt').exists():
        n += 1
    ix = asset_index()
    blocks, lines = [], []
    for iid in ids:
        f = finds.get(iid)
        if iid not in items or not f or not f.get('candidates'):
            print(f'   {iid}: nothing found to look through. Give it a link (its "sources" in plan.json), then '
                  f'python run.py broll {pdir.name} --again {iid}')
            continue
        block, item_lines = _choose_block(iid, {**items[iid], 'look': True}, f, ix, d)
        if not any(x.startswith('  WHOLE') for x in item_lines):
            print(f'   {iid}: no official or linked video of at most {WHOLE_MAX_S / 60:.1f} minutes among its finds: give it '
                  f'a link (its "sources" in plan.json), then python run.py broll {pdir.name} --again {iid}')
            continue
        blocks.append(block)
        lines += item_lines
    if not blocks:
        return None
    name = f'L{n:02d}.jpg'
    width = max(b.shape[1] for b in blocks)
    blocks = [np.hstack([b, np.zeros((b.shape[0], width - b.shape[1], 3), np.uint8)]) for b in blocks]
    imwrite(d / name, np.vstack(blocks), [cv2.IMWRITE_JPEG_QUALITY, 82])
    path = pdir / 'broll' / f'judge-look-{n:02d}.txt'
    from . import lessons, usestory
    path.write_text('\n'.join(preferences_block() + usestory.hint_lines(pdir, 'judge') + lessons.lines(pdir, 'judge') + [f'SHEET broll/sheets/{name}'] + lines + ['', f'WRITE: broll/judge-look-{n:02d}.json']) + '\n',
                    encoding='utf-8')
    print(f'-> {path.relative_to(pdir)}: one editkaro-asset-judge helper for it, then  python run.py broll {pdir.name} --place')
    return path


def judge_body(n, batch, head, hints=()):
    """2.1.0: the lines of broll/judge-NN.txt: his preferences first (once), what he did in earlier videos of this kind
    (a hint, 010 phase 4), the batch's head, then each sheet."""
    prefs = preferences_block() + list(hints)
    body = (prefs + [''] if prefs else []) + head + ([''] if head else [])
    for name, lines in batch:
        body += [f'SHEET broll/sheets/{name}'] + lines + ['']
    body.append(f'WRITE: broll/judge-{n:02d}.json')
    return body


def sheets(pdir, plan, finds, searched=None):
    """broll/sheets/ and judge-NN.txt: items that need a choice (3 a sheet), strong official items on
    quick-check sheets (12 a sheet); items with nothing found get no sheet. searched (1.1.0): the items this search
    looked for; the judges' answers about all the others are kept (broll/judge-00-kept.json) and they get no sheet.
    None: every answer goes."""
    import shutil
    from .common import imwrite
    import cv2
    d = pdir / 'broll' / 'sheets'
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    # a new search renumbers the candidates: the old judges' answers (C1, C2 ...) would point at the wrong ones,
    # but only for the items searched again
    from . import research
    research.save_judge_maps(pdir, finds, [load_json(j) or {} for j in judge_files(pdir, 'json')])  # 1.5.0
    kept = kept_answers(pdir, set(finds) - set(searched)) if searched is not None else None
    for old in [*judge_files(pdir, 'txt'), *judge_files(pdir, 'json'), pdir / 'picks.json']:
        old.unlink(missing_ok=True)
    answered = set()
    if kept and (kept['picks'] or kept['quick_check']['ok'] or kept['quick_check']['reject']):
        save_json(pdir / 'broll' / 'judge-00-kept.json', kept)
        answered = ({p['item'] for p in kept['picks']} | set(kept['quick_check']['ok'])
                    | {r.get('item') for r in kept['quick_check']['reject']})
    items = {it['id']: it for it in plan['items']}
    from .assets import index as asset_index
    ix = asset_index()
    finds = {i: f for i, f in finds.items() if not (f['candidates'] and f['candidates'][0].get('yours'))}  # yours: no judge
    choose = [i for i, f in finds.items() if f['candidates'] and i not in answered and not (f['status'] == 'strong'
              and f['candidates'][0].get('official') and not f['candidates'][0].get('given')   # a link: always seen
              and not f.get('loose') and items.get(i, {}).get('sure', True) and not look_of(items.get(i, {}), f)   # EK-019
              and not stretch(f['candidates'][0], items.get(i, {}).get('dur')))]   # 1.1.2: a long clip: its stretch is seen
    quick = [i for i, f in finds.items() if f['candidates'] and i not in choose and i not in answered]
    names, units = [], []
    # 1.5.0, the selectors: a researched subject's places sit together in one batch, with its sources shown whole
    groups = {}
    for iid in choose:
        groups.setdefault(finds[iid].get('subject'), []).append(iid)
    for key, ids in groups.items():
        unit_texts = []
        head, shown_w = subject_head(pdir, key, ids, finds, ix, d) if key else ([], set())
        for k in range(0, len(ids), SHEET_ITEMS):
            blocks, lines = [], []
            for iid in ids[k:k + SHEET_ITEMS]:
                block, item_lines = _choose_block(iid, items.get(iid, {}), finds[iid], ix, d, shown_w)
                blocks.append(block)
                lines += item_lines
            name = f'S{len(names) + 1:02d}.jpg'
            width = max(b.shape[1] for b in blocks)
            blocks = [np.hstack([b, np.zeros((b.shape[0], width - b.shape[1], 3), np.uint8)]) for b in blocks]
            imwrite(d / name, np.vstack(blocks), [cv2.IMWRITE_JPEG_QUALITY, 82])
            names.append(name)
            unit_texts.append((name, lines))
        units.append((unit_texts, head))
    for k in range(0, len(quick), QUICK_ITEMS):
        cells, lines = [], []
        for iid in quick[k:k + QUICK_ITEMS]:
            c = finds[iid]['candidates'][0]
            mid = c if c.get('still') else {**c, 'in': (c['in'] + c['out']) / 2}
            cells.append(_label(_frame(mid, mid.get('in', 0.0)), f"{iid} {c['c']}"))
            it = items.get(iid, {})
            lines.append(f"QUICK {iid}: {it.get('what')} -> {c['c']} {c.get('title')} {fmt_ts(c.get('in', 0))} (z {c['z']})")
        while len(cells) % 4:
            cells.append(np.zeros_like(cells[0]))
        grid = np.vstack([np.hstack(cells[j:j + 4]) for j in range(0, len(cells), 4)])
        name = f'Q{len(names) + 1:02d}.jpg'
        imwrite(d / name, grid, [cv2.IMWRITE_JPEG_QUALITY, 82])
        names.append(name)
        units.append(([(name, lines)], []))
    batches = []                     # [(texts, head lines)]: a subject with whole sources is a batch of its own
    for unit_texts, head in units:
        last = batches[-1] if batches else None
        if last and not head and not last[1] and len(last[0]) + len(unit_texts) <= BATCH_SHEETS:
            last[0].extend(unit_texts)
        else:
            batches.append((list(unit_texts), head))
    from . import usestory                                  # 2.1.0 (010 phase 4): what he did before, as a hint
    from . import lessons
    from . import oldsources
    earlier = usestory.hint_lines(pdir, 'judge') + lessons.lines(pdir, 'judge') + ([oldsources.JUDGE_RULE] if oldsources.on(pdir) else [])
    for n, (batch, head) in enumerate(batches, 1):
        (pdir / 'broll' / f'judge-{n:02d}.txt').write_text('\n'.join(judge_body(n, batch, head, earlier)) + '\n', encoding='utf-8')
    none = [i for i, f in finds.items() if not f['candidates']]
    print(f'-> {len(choose)} item(s) to choose, {len(quick)} quick check(s), {len(none)} with nothing found '
          f'(purple markers); {len(batches)} judge batch(es): broll/judge-NN.txt'
          + (f'; the judges\' answers about {len(answered)} item(s) not searched again are kept' if answered else ''))
    if batches:
        print(f'next: one editkaro-asset-judge helper per batch (all at once), then  python run.py broll {pdir.name} --place')
    return len(batches)


WHOLE_SHEETS_MAX = 8        # 1.5.0: whole-source sheets for one subject's batch (the rest: their best shots only)
WHOLE_PER_PLACE = 3         # ... and at most this many a place of the subject (one exact scene: not 3 uploads of it)


def subject_head(pdir, key, ids, finds, ix, d):
    """1.5.0: (the lines at the top of a researched subject's batch: its places, its sources shown whole (W<n>, the
    unmapped ones up to research.POOL_WHOLE_MAX_S, within the sheet budget), the maps the judge writes of them;
    the W numbers shown whole)."""
    from . import research
    ws, seen = [], set()
    for iid in ids:
        for c in finds[iid].get('candidates') or []:
            if c.get('whole') and c['c'] not in seen:
                seen.add(c['c'])
                ws.append(c)
    show = next((g['show'] for g in research.subjects(pdir) if g['key'] == key), key)
    all_ids = [i for i, f in finds.items() if f.get('subject') == key]
    out = [f'SUBJECT {key}: {show}: places {", ".join(all_ids)} (on these sheets: {", ".join(ids)}). Choose for them '
           'together: never the same stretch twice, and vary the moments (other outfits, places, expressions) where '
           'the places ask for a mood.']
    n_sheets, mapped, shown = 0, [], set()
    budget = min(WHOLE_SHEETS_MAX, WHOLE_PER_PLACE * len(all_ids))
    for c in ws:
        if research.mapped_whole(c['asset']):
            mapped.append(c)
            continue
        tiles = whole_tiles(c, research.POOL_WHOLE_MAX_S)
        need = -(-len(tiles) // (WHOLE_COLS * WHOLE_ROWS)) if tiles else 0
        if not tiles or n_sheets + need > budget:
            continue
        files = whole_sheet(c, tiles, d, f'W-{key}-{c["c"]}')
        n_sheets += len(files)
        shown.add(c['c'])
        out.append(f"WHOLE {c['c']} \"{c.get('title')}\" ({_source_kind(c)}, {fmt_ts(c['shot'][1])}{_quality(c, ix)}): every "
                   'shot in order, each frame labelled with its seconds (start-end): '
                   + ', '.join(f'broll/sheets/{x}' for x in files)
                   + f'. Any of the places above may pick it: "pick": "{c["c"]}" with in/out in those seconds.')
    for c in mapped:
        out.append(f"MAPPED {c['c']} \"{c.get('title')}\": its map is known; its best stretches are among the candidates")
    if n_sheets:
        out.append('MAPS: you look through each WHOLE source above, so write its map too, in "maps": [{"source": "W3", '
                   '"stretches": [{"start": 12.0, "end": 15.5, "who": "...", "what": "...", "mood": "cute", "shot": '
                   f'"close", "bad": ""}}]}}]. Moods: {", ".join(research.MOODS)}; shots: {", ".join(research.SHOTS)}. '
                   '"who" only from what you see (a costume, the setting, the title, a caption), never a guess from a '
                   'face; "bad": a logo or title card, text over the picture, black, another creator\'s face.')
    return out, shown


# ---------------------------------------------------------------- placing on V2

def merge_picks(pdir):
    """The judges' answers (judge-NN.json) joined into picks.json, with your own choices from the review studio
    (broll/owner-picks.json: a candidate, a trim, or none) laid over them."""
    judges = judge_files(pdir, 'json')
    if not judges:
        out = load_json(pdir / 'picks.json', {}) or {'picks': [], 'quick_check': {'ok': [], 'reject': []}}
    else:
        out = {'picks': [], 'quick_check': {'ok': [], 'reject': []}, 'notes': ''}
        judged = [load_json(j) or {} for j in judges]
        try:                                                # 2.1.0 (010 phase 3): what the judges saw and why they passed
            from . import libraryfirst                      # a candidate over (`about`, `looked`)
            libraryfirst.keep_judge_notes(pdir, judged, load_json(pdir / 'broll' / 'finds.json', {}) or {})
        except Exception as e:
            if e.__class__.__name__ == 'NotInTests':
                raise
        if any(x.get('maps') for x in judged):              # 1.5.0: the maps the judges wrote, kept in the library
            from .research import save_judge_maps
            save_judge_maps(pdir, load_json(pdir / 'broll' / 'finds.json', {}) or {}, judged)
        for d in judged:                                    # 1.2.0: a later answer about an item wins (--look)
            lay_answers(out, d)
        save_json(pdir / 'picks.json', out)
    mine = (load_json(pdir / 'broll' / 'owner-picks.json', {}) or {}).get('items') or {}
    if mine:
        out = {**out, 'picks': [p for p in out['picks'] if p.get('item') not in mine] +
               [{'item': iid, **v, 'sure': True, 'by': 'you'} for iid, v in mine.items()],
               'quick_check': {**out['quick_check'], 'ok': [i for i in out['quick_check']['ok'] if i not in mine]}}
    return out


def verdict(item, find, picks):
    """What the judges said about an item: {'state', 'cand', 'in', 'out', 'why'} with state
    'pick' (place it), 'unsure' (the judge's choice, but not sure: candidates.otio), 'rejected' (nothing right),
    'unjudged' (candidates nobody judged yet: the best one goes to candidates.otio) or 'nothing' (nothing found)."""
    cands = (find or {}).get('candidates') or []
    if not cands:
        return {'state': 'nothing'}
    if cands[0].get('yours'):                           # your own file: you chose it, nobody judges it
        c = cands[0]
        return {'state': 'pick', 'cand': c, 'in': c.get('in', 0.0), 'out': c.get('out', item.get('dur', 3.0)), 'why': 'your file'}
    p = next((x for x in picks['picks'] if x.get('item') == item['id']), None)
    rej = next((r for r in picks['quick_check']['reject'] if r.get('item') == item['id']), None)
    if p is None and rej:
        return {'state': 'rejected', 'why': rej.get('why', '')}
    if p is None and item['id'] in picks['quick_check']['ok']:
        p = {'pick': cands[0]['c'], 'sure': True}
    if p is None:
        c = next((x for x in cands if not x.get('whole')), None)    # 1.5.0: never the first seconds of a W source
        if c is None:
            return {'state': 'nothing'}
        return {'state': 'unjudged', 'cand': c, 'in': c.get('in', 0.0), 'out': c.get('out', item.get('dur', 3.0))}
    c = next((x for x in cands if x['c'] == p.get('pick')), None) if p.get('pick') else None
    if not c:
        return {'state': 'rejected', 'why': p.get('why', '')}
    out = {'cand': c, 'in': p.get('in', c.get('in', 0.0)), 'out': p.get('out', c.get('out', item.get('dur', 3.0))),
           'why': p.get('why', '')}
    small = small_gif_problem(item, c, cands, p)
    if small:                                           # EK-019: it waits in candidates.otio; --place says what to do
        return {**out, 'state': 'unsure', 'why': small, 'small_gif': True}
    return {**out, 'state': 'unsure' if p.get('sure') is False else 'pick'}


RUN_ON_LIMIT = 12.0          # 1.1.1: the longest a clip runs on past its shot


def runs_on(it, c):
    """1.1.1 (the owner, 2026-12-12: "the explanation is around 5 seconds and you are showing only a 2-second clip:
    increase the clip timing and match it with the explanation"): may this clip run on past its shot in the source,
    as long as the words need? Yes for the owner's own links (a scene pack, a compilation, an edit of that character:
    every shot shows her) and for items the planner marks "run_on"; a trailer (other people's shots next) only then."""
    if c.get('still'):
        return False
    return bool(it.get('run_on', bool(c.get('given'))))


def trim_shot(c, a, b):
    """1.1.3: the shot a trim sits in. The search's shot when the trim is inside it (or overlaps it); a judge's trim
    elsewhere in the source (another moment of the same trailer) is its own shot: the search's shot says nothing
    about it, and using it let a clip run on into other people's shots (the owner's fifth look)."""
    lo, hi = c.get('shot') or (a, b)
    if b <= lo or a >= hi:
        return a, b
    return lo, hi


def piece_room(c, a, b, run_on=False, left=None):
    """How long a B-roll from this candidate can be: its whole shot in the source (a still: any length); running on
    (1.1.1): to the source's end (`left`: seconds after the trim's start, when known), at most RUN_ON_LIMIT."""
    if c.get('still'):
        return 1e9
    lo, hi = trim_shot(c, a, b)
    if run_on:
        return max(b - a, hi - lo, min(RUN_ON_LIMIT, left if left else RUN_ON_LIMIT))
    return max(b - a, hi - lo)


def piece_start(c, a, b, want, run_on=False):
    """Where in the source a piece of this length starts: around the judge's trim, inside its shot (running on,
    1.1.1: from the trim's start, past the shot's end)."""
    lo, hi = trim_shot(c, a, b)
    if run_on and want > max(hi, b) - min(lo, a):
        return max(0.0, min(lo, a))
    lo, hi = min(lo, a), max(hi, b)
    s0 = (a + b) / 2 - want / 2
    return max(0.0, max(lo, min(s0, hi - want)))


def word_gaps(timeline, words):
    """Clean times between kept words (where a B-roll may end)."""
    out = []
    for a, b in zip(words, words[1:]):
        if word_kept(timeline, a) and word_kept(timeline, b):
            x, y = word_span(timeline, a)[1], word_span(timeline, b)[0]
            if x is not None and y is not None and y >= x:
                out.append((x + y) / 2)
    return np.array(out)


def shortest(room, asked, flash=FLASH):
    """1.1.0: the shortest a B-roll may be. MIN_BROLL (1 s) as before, but a flash (down to `flash`, 0.4 s) when its
    whole shot in the source is shorter than that (trailers cut fast) or the plan asks for a quick burst
    (dur_range under 1 s). flash 0: never under MIN_BROLL."""
    if not flash or flash >= MIN_BROLL:
        return MIN_BROLL
    return max(flash, min(MIN_BROLL, room, asked))


CORNER_SCALE = 0.30          # 1.1.0: a corner picture's box, as a share of the frame
CORNER_MARGIN = 0.04
CORNERS = ('top-left', 'top-right', 'bottom-left', 'bottom-right')


def corner_box(corner):
    """The box of a small picture in a corner (the owner's review: photos around his face, not over it)."""
    corner = corner if corner in CORNERS else 'top-right'
    half = CORNER_SCALE / 2
    cx = CORNER_MARGIN + half if corner.endswith('left') else 1 - CORNER_MARGIN - half
    cy = CORNER_MARGIN + half if corner.startswith('top') else 1 - CORNER_MARGIN - half
    return {'scale': CORNER_SCALE, 'cx': round(cx, 4), 'cy': round(cy, 4), 'corner': corner}


RING_TILE = 0.25             # 1.1.1: a ring photo's height, as a share of the frame's (smaller when many)
RING_ASPECT = 0.8            # its width / height: portrait photos
RING_MARGIN = 0.03           # from the frame's edge, a share of its height
RING_STEP = 0.2              # the shortest step between two ring photos (each stays to the end of the ring)
RING_STYLES = ('edge', 'cover', 'pile')   # 1.1.3: around your face (the default), or a wall that covers the whole
#                                          screen; 2.1.0: or a pile of tilted photos that ends up covering it
RING_FACE = (0.5, 0.42)      # 1.1.3: where your face usually is: a wall's photos come from the outside in, to it
PILE_FIRST_H = 0.42          # 2.1.0: the pile's first photos (portraits), a share of the frame's height ...
PILE_SMALL_H = 0.56          # ... growing to this before the corners
PILE_CORNER_H = 0.6          # then up to four wide photos over the four quarters of the frame (grown when needed) ...
PILE_FACE_H = 0.74           # ... and the last one, wide, over your face
PILE_WIDE = 1.5              # the wide photos' width / height
PILE_AROUND = ((0.14, 0.27), (0.86, 0.31), (0.16, 0.71), (0.84, 0.73), (0.31, 0.17), (0.69, 0.84), (0.12, 0.49),
               (0.88, 0.52), (0.32, 0.83), (0.69, 0.16))   # the first photos: around you, left and right in turn
PILE_CORNERS = ((0.26, 0.27), (0.74, 0.73), (0.75, 0.26), (0.25, 0.74))   # top left, bottom right, top right, bottom left
PILE_TILT = (-7, 9, -11, 6, -9, 12, -5, 10, -12, 7, -8, 11)   # the first photos' tilt in degrees, left and right in turn
PILE_CORNER_TILT = (-6, 5, 7, -4)
PILE_LAST_TILT = 3           # the last photo (over your face)
PILE_MASK = (192, 108)       # the grid the pile's cover is checked on (every cell covered at the end)


def _pile_mask(boxes, ar):
    """How much of the frame a pile's boxes cover together (0-1), on a PILE_MASK grid."""
    from PIL import Image, ImageDraw
    gw = max(16, int(round(PILE_MASK[1] * ar)))
    gh = PILE_MASK[1]
    m = Image.new('L', (gw, gh), 0)
    d = ImageDraw.Draw(m)
    for b in boxes:
        d.polygon(pile_corners(b, gw, gh), fill=255)
    return sum(1 for v in m.getdata() if v) / float(gw * gh)


def pile_corners(box, W, H):
    """The four corners (pixels) of a pile photo's box, tilted by its angle around its centre."""
    cx, cy, w, h = box['cx'] * W, box['cy'] * H, box['w'] * W / 2, box['h'] * H / 2
    a = math.radians(-float(box.get('angle') or 0))   # (positive = turned to the left, as PIL's rotate)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))]


def pile_boxes(n, W=1920, H=1080):
    """2.1.0 (the owner, 2026-12-14: "one photo come, second photo come with more zoom but on tilted angle, then third,
    fourth, until it will cover the whole screen"): the boxes of n photos that land one on another, each a little
    bigger than the one before, tilted left and right in turn: first portraits around you (clear of your face), then up
    to four wide ones over the frame's four quarters, the last one over your face. Together they cover
    the whole screen at the end (checked on a grid; the last five grow a little until they do), the first ones peeking
    out under them. Each box as in ring_boxes, with "angle" (degrees) and "pile": True."""
    if n <= 0:
        return []
    ar = W / H
    fx, fy = RING_FACE
    corners = min(4, n - 1)                              # (the first ones stay clear of your face, the rest cover it)
    first = n - 1 - corners                              # the portraits before the corners
    grow = 1.0
    for _ in range(80):
        boxes = []
        for k in range(n):
            if k < first:
                f = k / max(1, first - 1) if first > 1 else 0.0
                h = PILE_FIRST_H + (PILE_SMALL_H - PILE_FIRST_H) * f
                (x, y), lap = PILE_AROUND[k % len(PILE_AROUND)], k // len(PILE_AROUND)
                x, y = x + 0.03 * lap * (1 if x < 0.5 else -1), y + 0.04 * lap   # a second lap a little inwards
                aspect, tilt = RING_ASPECT, PILE_TILT[k % len(PILE_TILT)]
            elif k < n - 1:
                (x, y), h, aspect = PILE_CORNERS[k - first], PILE_CORNER_H * grow, PILE_WIDE
                tilt = PILE_CORNER_TILT[k - first]
            else:
                x, y, h, aspect = fx, fy, PILE_FACE_H * grow, PILE_WIDE
                tilt = PILE_LAST_TILT if n % 2 else -PILE_LAST_TILT
            w = h * aspect / ar                          # as a share of the width
            boxes.append({'scale': round(h, 4), 'cx': round(x, 4), 'cy': round(y, 4), 'w': round(w, 4),
                          'h': round(h, 4), 'angle': tilt, 'pile': True})
        if _pile_mask(boxes, ar) >= 1.0:
            break
        grow *= 1.03
    for b in boxes[first:]:                              # a little more, so no sliver of the frame stays open
        b['h'] = b['scale'] = round(b['h'] * 1.02, 4)
        b['w'] = round(b['w'] * 1.02, 4)
    return boxes

def cover_boxes(n, W=1920, H=1080):
    """1.1.3 (the owner, 2026-12-12: "multiple good actress faces coming on the screen until it's totally cover up the
    screen"): the boxes of n photos that together cover the whole frame, edge to edge: in rows (each row's photos
    share its width; as many rows as make the photos closest to RING_ASPECT, portrait), in the order they appear: from
    the outside in, so your face, in the middle, is covered last. Each box as in ring_boxes, with "cover": True."""
    if n <= 0:
        return []
    ar = W / H
    best = None
    for rows in range(1, n + 1):
        per = [n // rows + (1 if r < n % rows else 0) for r in range(rows)]
        err = sum(abs(math.log((ar * rows / k) / RING_ASPECT)) for k in per) / rows
        if best is None or err < best[0] - 1e-9:
            best = (err, per)
    per = best[1]
    cells = [((c + 0.5) / k, (r + 0.5) / len(per), 1 / k, 1 / len(per)) for r, k in enumerate(per) for c in range(k)]
    fx, fy = RING_FACE
    cells.sort(key=lambda b: (-round(math.hypot((b[0] - fx) * ar, b[1] - fy), 2), b[1], b[0]))
    return [{'scale': round(h, 4), 'cx': round(x, 4), 'cy': round(y, 4), 'w': round(w, 4), 'h': round(h, 4),
             'cover': True} for x, y, w, h in cells]


def ring_boxes(n, W=1920, H=1080, style='edge'):
    """1.1.1 (the owner, 2026-12-12: "starting from top left, then next, then next, to ending at the top right, a
    rectangular edge loop"): the boxes of n small portrait photos around the frame's edge, in the order they appear:
    from the top-left corner down the left side, along the bottom and up the right side to the top-right corner. The
    top middle stays clear for your face. A photo sits in each of the four corners; the others are shared out by each
    side's length, evenly spaced, the photos as big as fits (at most RING_TILE of the height). Each box: cx, cy (shares
    of the frame), w, h (shares of its width and height), scale (= h, for the previews). style "cover" (1.1.3): a wall
    of photos over the whole screen instead (cover_boxes); "pile" (2.1.0): tilted photos piling up (pile_boxes)."""
    if style == 'cover':
        return cover_boxes(n, W, H)
    if style == 'pile':
        return pile_boxes(n, W, H)
    if n <= 0:
        return []
    ar = W / H
    h = RING_TILE
    while True:
        w = h * RING_ASPECT / ar                             # as a share of the width
        mx = RING_MARGIN / ar
        xl, xr = mx + w / 2, 1 - mx - w / 2
        yt, yb = RING_MARGIN + h / 2, 1 - RING_MARGIN - h / 2
        runs = [((xl, yt), (xl, yb)), ((xl, yb), (xr, yb)), ((xr, yb), (xr, yt))]
        lens = [abs(q[1] - p[1]) + abs(q[0] - p[0]) * ar for p, q in runs]     # in frame heights
        size = [h, w * ar, h]                                # a photo's length along each side, in frame heights
        if n >= 4:
            share = [(n - 4) * ln / sum(lens) for ln in lens]
            inner = [int(v) for v in share]
            for k in sorted(range(3), key=lambda k: inner[k] - share[k])[:(n - 4) - sum(inner)]:
                inner[k] += 1
            fits = all(ln / (m + 1) >= sz * 1.04 for ln, m, sz in zip(lens, inner, size))
        else:
            fits = True
        if fits or h <= 0.08:
            break
        h -= 0.005
    if n >= 4:
        pts = [runs[0][0]]
        for (p, q), m in zip(runs, inner):
            pts += [(p[0] + (q[0] - p[0]) * j / (m + 1), p[1] + (q[1] - p[1]) * j / (m + 1)) for j in range(1, m + 1)]
            pts.append(q)
    else:                                                    # fewer than four: the corners, start and end first
        pts = [runs[0][0], runs[2][1], runs[1][0]][:n]
        pts.sort(key=lambda pt: [runs[0][0], runs[1][0], runs[2][1]].index(pt))
    return [{'scale': round(h, 4), 'cx': round(x, 4), 'cy': round(y, 4), 'w': round(w, 4), 'h': round(h, 4)}
            for x, y in pts]


def lay_out(wanted, keep_zones, v1_cuts, gaps, total):
    """wanted: [{'id', 'priority', 't0', 't1', 'min', 'max', 'cand_len', 'least'}] -> placed [(id, t0, t1)], moved-out
    ids. The placing rules (phase-3-broll.md, section 3.8). cand_len: how long the chosen piece can be (its whole shot);
    least: the shortest it may be (MIN_BROLL, or a flash: `shortest`)."""
    placed, missed = [], []
    for w in sorted(wanted, key=lambda x: (x.get('priority', 2), x['t0'])):
        room = w.get('cand_len', 1e9)
        least = w.get('least', MIN_BROLL)
        t0, t1 = w['t0'], min(w['t1'], w['t0'] + room)
        if t1 - t0 < least - EPS and least <= room:                         # a quickly named film: at least 1 s, when its shot allows
            t1 = t0 + least
        if len(gaps) and not w.get('ring'):             # end in a gap between words (moved by up to 0.3 s; a ring's
            g = gaps[np.argmin(np.abs(gaps - t1))]       # photos keep their even steps, 1.1.1)
            if abs(g - t1) <= 0.3 and max(w['min'], least) <= g - t0 <= room:
                t1 = g
        for c in ([] if w.get('ring') else v1_cuts):    # hide a jump cut near an edge (a ring covers none)
            if 0 < c - t1 <= JUMP_COVER and c - t0 <= min(w['max'], room):
                t1 = c + 0.04
            if 0 < t0 - c <= JUMP_COVER:
                t0 = c
                t1 = min(t1, t0 + room)                 # 1.1.3: still inside its piece (never into other shots)
        t1 = min(t1, total)
        if t1 - t0 < least - EPS:
            missed.append((w['id'], f'its piece is shorter than {least:g} s'))
            continue
        # next to B-roll already placed (more important, or earlier) and keep-face stretches: start where the one
        # before ends (at most MAX_SLIP late, so the picture still meets its words) and end where the next begins
        # (1.1.0: a small picture in a corner leaves your face on screen: keep-face stretches don't stop it)
        busy = sorted([(p[1], p[2]) for p in placed] + ([] if w.get('boxed') else [tuple(z) for z in keep_zones]))
        late, start = False, t0
        for a, b in busy:
            if a <= t0 < b:
                if b - start > MAX_SLIP + EPS:
                    late = True
                    break
                t0 = b
        if t0 > start:                                  # started late: still at least 1 s, when its piece allows
            t1 = min(max(t1, t0 + least), t0 + room, total)
        nxt = [a for a, b in busy if t0 < a < t1]
        if nxt:
            t1 = min(nxt)
        if late or t1 - t0 < least - EPS:
            missed.append((w['id'], 'no room: a more important B-roll or a keep-face stretch is there'))
            continue
        placed.append((w['id'], round(t0, 3), round(t1, 3)))
    placed.sort(key=lambda p: p[1])
    rooms = {w['id']: w.get('cand_len', 1e9) for w in wanted}
    for k in range(len(placed) - 1):                    # no face glimpse under 0.8 s between two B-rolls: the first
        a, b = placed[k], placed[k + 1]                  # runs on to the next, or the next starts sooner, but only as
        gap = b[1] - a[2]                                # far as its piece allows (1.1.3: never into other shots)
        if not 0 < gap < MIN_FACE_GLIMPSE:
            continue
        if b[1] - a[1] <= rooms.get(a[0], 1e9) + EPS:
            placed[k] = (a[0], a[1], b[1])
        elif b[2] - a[2] <= rooms.get(b[0], 1e9) + EPS:
            placed[k + 1] = (b[0], a[2], b[2])
    return placed, missed


FACE_WINDOW_S = 60.0        # 1.2.0, face first (the owner: "my talking-head footage should remain the primary
CLIPS_MAX = 0.6             # visual"): in any minute, full-screen clips on at most this much of it (his accepted
CLIP_RUN_MAX = 10.0         # first full edit: 40 % over the video, 57 % in its busiest minute, 8 s the longest run)
FACE_MIN = 0.5              # ... and his face on at least this much of the whole video


def face_first(timeline):
    """NOTEs where clips take over from the face: a minute mostly clips, a long run of clips, a video mostly clips.
    -> [str] (nothing is changed or blocked). EK-019: asked only with settings "face_share_rule": true."""
    fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / fps)
    full = sorted((float(Fraction(it['rec_f']) / fps), float(Fraction(it['rec_f'] + it['len_f']) / fps))
                  for it in timeline['tracks'].get('V2') or [] if it.get('layout', 'full') == 'full')
    if not full or total <= 0:
        return []

    def cov(a, b):
        return sum(max(0.0, min(y, b) - max(x, a)) for x, y in full)
    notes, busy = [], []
    for k in range(int(max(0.0, total - FACE_WINDOW_S) / 5) + 1):
        a = k * 5.0
        if cov(a, a + FACE_WINDOW_S) > CLIPS_MAX * min(FACE_WINDOW_S, total - a) and total - a >= FACE_WINDOW_S / 2:
            if busy and a <= busy[-1][1]:
                busy[-1][1] = a + FACE_WINDOW_S
            else:
                busy.append([a, a + FACE_WINDOW_S])
    for a, b in busy:
        b = min(b, total)
        notes.append(f'clips cover {cov(a, b) / (b - a):.0%} of {fmt_ts(a)}-{fmt_ts(b)}: bring the face back between '
                     f'them (face first: at most about {CLIPS_MAX:.0%} clips in any minute)')
    runs, cur = [], None
    for a, b in full:
        if cur and a - cur[1] < 0.8:                    # (a glimpse of the face under 0.8 s doesn't count)
            cur[1] = max(cur[1], b)
        else:
            if cur:
                runs.append(cur)
            cur = [a, b]
    runs.append(cur)
    for a, b in runs:
        if b - a > CLIP_RUN_MAX:
            notes.append(f'{b - a:.0f} s of clips in a row at {fmt_ts(a)}: the face back in between (at most about '
                         f'{CLIP_RUN_MAX:.0f} s), unless that scene is the point')
    face = 1 - cov(0.0, total) / total
    if face < FACE_MIN:
        notes.append(f'the face is on screen {face:.0%} of the video: clips should support him, not replace him '
                     f'(at least about {FACE_MIN:.0%})')
    return notes


def _prefetch_pieces(placed, items, choice, todo_weak, guess, height):
    """2.1.0 (vision 009): every piece --place is about to fetch (the placed clips, then the likely matches for the
    candidates timeline), with the very same arguments, a few at a time (downloads.py). The loops then find them ready."""
    from . import assets, downloads
    jobs = []
    for iid, t0, t1 in placed:
        c, a, b, _sure = choice[iid]
        if c.get('still') or not assets.site_of(c['asset'])[0]:
            continue
        want_len = t1 - t0
        s0 = piece_start(c, a, b, want_len, runs_on(items[iid], c))
        jobs.append(downloads.job(assets.piece, c['asset'].partition(':')[2], s0, s0 + want_len, height,
                                  assets.site_of(c['asset'])[0], group=c['asset']))
    for iid in todo_weak:
        best, dur = guess[iid]['cand'], float(items[iid].get('dur', 3.0))
        if best.get('still') or not assets.site_of(best['asset'])[0]:
            continue
        s = piece_start(best, guess[iid]['in'], guess[iid]['out'], dur)
        jobs.append(downloads.job(assets.piece, best['asset'].partition(':')[2], s, s + dur, height,
                                  assets.site_of(best['asset'])[0], group=best['asset']))
    downloads.prefetch(jobs, patient=True)       # EK-017: nothing else to do meanwhile: a refused piece is waited for


def _piece(aid, a, b, height):
    """assets.piece() for --place: a piece YouTube refuses is waited for (EK-017). -> (path, offset, refused)."""
    from . import assets, youtube
    youtube.watch()
    with youtube.patiently():
        pth, off = assets.piece(aid.partition(':')[2], a, b, height, assets.site_of(aid)[0])
    return pth, off, not pth and (youtube.slowed() or aid.removeprefix('yt:') in youtube.line())


def _clip(aid, a, b, height, draft=False):
    """The file of a placed clip: (path, offset, refused, is it a small copy that stands in). draft (EK-017 phase 2): the
    sharp piece when it is on disk, else the small copy the search left; only a clip without one is fetched now."""
    from . import assets, standins
    if draft:
        site, vid = assets.site_of(aid)
        pth, off = assets.piece_here(vid, a, b, site)
        if pth:
            return pth, off, False, False
        pth = standins.copy_of(aid)
        if pth:
            return pth, 0.0, False, True
    return (*_piece(aid, a, b, height), False)


def place(pdir, quiet=False, draft=False):
    import shutil
    from fractions import Fraction
    from . import assets, maps, proofpages, streamclip
    from .common import probe, rate
    plan, problems = check_plan(pdir, quiet=True)
    if problems:
        die('the plan has problems: python run.py broll ' + pdir.name + ' --check')
    backup_library()                                     # 010: a copy before --place adds its uses
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    picks = merge_picks(pdir)
    down = [i for i, f in finds.items() if f.get('library_only') and i in {x['id'] for x in plan['items']}
            and verdict(next(x for x in plan['items'] if x['id'] == i), f, picks)['state'] == 'rejected']
    if down and not quiet:                              # 2.1.0 (010 phase 3): the library had its say; the internet is next
        print(f'-> the judges turned the library moments down for {", ".join(down)}: '
              f'python run.py broll {pdir.name} --turned-down searches them on the internet now')
    timeline = load_json(pdir / 'timeline.json')
    project = load_json(pdir / 'project.json', {}) or {}
    words = load_json(pdir / 'transcript' / 'words.json') or []
    tl_fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / tl_fps)
    items = {it['id']: it for it in plan['items'] if not it.get('dropped') and not it.get('removed_by_you') and 'at' in it}
    keep_zones = [(it['at'], it['at'] + float(it.get('dur', 0))) for it in items.values() if it['type'] == 'keep_face']
    v1_cuts = [it['rec_in'] for it in timeline['tracks']['V1'][1:]]
    gaps = word_gaps(timeline, words)
    flash = float(settings().get('broll_flash', FLASH) or 0)
    ix_assets = assets.index().get('assets', {})          # (1.1.1: a source's length, for a clip that runs on)
    wanted, choice, todo_missing, todo_weak, guess, reasons = [], {}, [], [], {}, {}
    yours = your_files(pdir)['by_id']
    for iid, it in items.items():
        if it['type'] in ('keep_face',):
            continue
        own = own_file(pdir, it, yours)                 # looked at now, not as the search saw it: a newer version of the
        if own:                                         # file, saved under the same name, plays in its own length
            c = your_candidate(own, float(it.get('dur', 3.0)), float(it.get('mine_from') or 0))
            v = {'state': 'pick', 'cand': c, 'in': c.get('in', 0.0), 'out': c.get('out', it.get('dur', 3.0)), 'why': 'your file'}
        elif it.get('stream') is not None:              # another moment of his own recording: made when its place is known
            c = streamclip.candidate(pdir, it)
            v = {'state': 'pick', 'cand': c, 'in': 0.0, 'out': c['out'], 'why': 'your own recording'}
        elif it['type'] == 'proof':                     # EK-025: the page that proves a fact; without one his face stays
            c = proofpages.candidate(pdir, it)
            if not c:
                continue
            v = {'state': 'pick', 'cand': c, 'in': 0.0, 'out': c.get('out', it.get('dur', 3.0)), 'why': 'the page that proves it'}
        elif it['type'] == 'map':                       # EK-032: drawn from its own sources, never judged
            c = maps.candidate(pdir, it)
            if not c:
                continue
            v = {'state': 'pick', 'cand': c, 'in': 0.0, 'out': c['out'], 'why': 'a map'}
        else:
            v = verdict(it, finds.get(iid), picks)
        if v['state'] != 'pick' and it.get('none_found'):   # 2.1.0 (the owner): he looked too and found nothing:
            if v['state'] in ('unsure', 'unjudged') and v.get('cand'):   # the best there is goes in, or his face
                v = {**v, 'state': 'pick'}                  # stays (no purple card); the critic doesn't score it
            else:
                continue
        if v['state'] != 'pick':
            if v['state'] in ('unsure', 'unjudged'):
                todo_weak.append(iid)
                guess[iid] = v
                reasons[iid] = (f'A GIF waits in the "candidates" timeline: {v["why"]}' if v.get('small_gif') else
                                f'A likely match waits in the "candidates" timeline (the judge wasn\'t sure: {v["why"]})'
                                if v['state'] == 'unsure' else 'Only a weak match: my best guess is in the "candidates" timeline')
            else:
                todo_missing.append(iid)
                if v['state'] == 'rejected':
                    reasons[iid] = f'Nothing right was found ({v["why"]})' if v.get('why') else 'Nothing right was found'
            continue
        c, a, b, sure = v['cand'], v['in'], v['out'], bool(it.get('sure', True))
        dur = float(it.get('dur', 3.0))
        rng = it.get('dur_range') or [max(MIN_BROLL, dur - 1), dur + 1]
        run_on = runs_on(it, c)
        left = None
        if run_on:
            dur_src = (ix_assets.get(c.get('asset')) or {}).get('duration') or c.get('duration')
            left = float(dur_src) - a if dur_src else None
        cand_len = piece_room(c, a, b, run_on, left)
        choice[iid] = (c, a, b, sure)
        least = shortest(cand_len, rng[0], flash)
        if it.get('layout') == 'ring':                  # 1.1.1: a ring photo stays on: its step can be short
            least = min(least, max(RING_STEP, rng[0]))
        wanted.append({'id': iid, 'priority': maps.turn(it), 't0': it['at'], 't1': it['at'] + dur,
                       'min': max(least, rng[0]), 'max': rng[1], 'cand_len': cand_len, 'least': least,
                       'boxed': it.get('layout') in ('corner', 'ring'), 'ring': it.get('layout') == 'ring'})
    from . import voiceonly
    if voiceonly.on(timeline):                           # EK-032: only his voice: each picture stays until the next one
        voiceonly.stretch(wanted, total)
        v1_cuts = []                                     # (a cut in a dark picture is no jump cut to hide)
    placed, moved = lay_out(wanted, keep_zones, v1_cuts, gaps, total)
    if not draft:                                        # (a draft waits for no download: standins.py)
        _prefetch_pieces(placed, items, choice, todo_weak, guess, int(timeline.get('height') or 1080))
    from . import oldsources                             # EK-032: a chosen old picture is fetched big (the search had a small copy)
    wide = {} if draft else oldsources.sharpen([(choice[p[0]][0]['asset'], choice[p[0]][0]['file'], oldsources.moves_in(items[p[0]], picks, p[0]))
                                                for p in placed if choice[p[0]][0].get('old')])
    # the media and the V2 items
    timeline['tracks']['V2'] = []
    timeline['media'] = {k: m for k, m in timeline['media'].items()      # the old B-roll goes; polish's pictures stay
                         if m.get('kind') not in ('asset', 'still') or m.get('polish')}
    timeline['markers'] = [m for m in timeline['markers'] if m.get('by') != 'broll']
    height = int(timeline.get('height') or 1080)
    ix = assets.index()
    credits, n_media = [], 0
    for iid, t0, t1 in placed:
        it = items[iid]
        c, a, b, sure = choice[iid]
        n_media += 1
        mid = f'a{n_media}'
        aid = c['asset']
        rec_f, len_f = frame_span(t0, t1, tl_fps)
        if c.get('moment'):
            pth = streamclip.make(pdir, timeline, iid, c['moment'], rec_f, len_f)
            info = probe(str(pth))
            media = {'path': str(pth), 'kind': 'asset', 'asset': aid, 'fps': info.get('avg_frame_rate'), 'duration': info['duration']}
            src_in, src_out = 0.0, round(float(Fraction(len_f) / tl_fps), 3)
            used = [c['moment'][0], round(c['moment'][0] + src_out, 3)]
        elif c.get('still'):
            path = Path(wide.get(aid) or c.get('path') or c['file'])
            if path.suffix.lower() in ('.gif', '.mp4', '.webm', '.mov'):
                media = {'path': str(path), 'kind': 'asset', 'asset': aid, 'fps': None, 'duration': None}
            else:
                media = {'path': str(path), 'kind': 'still', 'asset': aid, 'fps': None, 'duration': None}
            src_in, src_out = 0.0, round(t1 - t0, 3)
            used = None
        elif assets.site_of(aid)[0]:                   # YouTube, Dailymotion or the Internet Archive
            want_len = t1 - t0
            s0 = piece_start(c, a, b, want_len, runs_on(it, c))
            pth, off, refused, small = _clip(aid, s0, s0 + want_len, height, draft)
            if not pth:
                todo_missing.append(iid)
                reasons[iid] = 'Found, but YouTube refuses it for now (--place again in an hour, or after a new login ' \
                               'file: python run.py login)' if refused else \
                               'Found, but its piece could not be downloaded (try --place again later)'
                continue
            info = probe(str(pth))
            media = {'path': str(pth), 'kind': 'asset', 'asset': aid, 'offset': off, 'fps': info.get('avg_frame_rate'),
                     'duration': info['duration'], 'width': info.get('width'), 'height': info.get('height'),
                     **({'draft': True} if small else {})}
            src_in, src_out = round(s0 - off, 3), round(s0 - off + want_len, 3)
            used = [s0, s0 + want_len]
        else:                                          # a stock clip or your own copy, used in place
            pth = Path(c['video'])
            info = probe(str(pth))
            media = {'path': str(pth), 'kind': 'asset', 'asset': aid, 'fps': info.get('avg_frame_rate'),
                     'duration': info['duration']}
            src_in, src_out = round(a, 3), round(a + (t1 - t0), 3)
            used = [a, a + (t1 - t0)]
        timeline['media'][mid] = {**media, 'edit_copy': None}
        label = f"{iid} {it.get('what') or it.get('describe')}"[:80]
        timeline['tracks']['V2'].append({'media': mid, 'src_in': src_in, 'src_out': src_out, 'rec_in': round(float(Fraction(rec_f) / tl_fps), 6),
                                         'rec_f': rec_f, 'len_f': len_f, 'plan': iid, 'layout': it.get('layout', 'full'),
                                         'still': media['kind'] == 'still', 'label': label, **oldsources.placed(picks, c, iid)})
        if c.get('moment'):                             # (its webcam fits the voice: clipedges.py never moves it)
            timeline['tracks']['V2'][-1]['moment'] = used
        if aid.startswith('page:'):                     # EK-025: which page, and the second its line is marked
            timeline['tracks']['V2'][-1]['page'] = {'id': aid.split('/', 1)[-1], 'marked_at': c.get('marked_at')}
        if it.get('layout') == 'corner':                # 1.1.0: a small picture in a corner, your face stays on screen
            timeline['tracks']['V2'][-1]['box'] = corner_box(it.get('corner'))
        if it.get('layout') == 'ring':                  # 1.1.1: one photo of a ring around your face (boxes below)
            timeline['tracks']['V2'][-1]['ring'] = str(it.get('ring') or 'R1')
            if it.get('ring_style') in ('cover', 'pile'):   # 1.1.3: the photos cover the whole screen in the end
                timeline['tracks']['V2'][-1]['ring_style'] = it['ring_style']   # (2.1.0: or pile up, tilted)
            if it.get('ring_style_cold_open'):          # 1.1.4: in the cold open (the hook) another way
                timeline['tracks']['V2'][-1]['ring_style_cold_open'] = it['ring_style_cold_open']
        if not sure:
            timeline['markers'].append({'at': t0, 'frame': rec_f, 'color': 'yellow', 'name': f'{iid} check',
                                        'note': f"placed, but the planner wasn't sure: {it.get('reason', '')}", 'id': iid,
                                        'by': 'broll', 'dur': round(t1 - t0, 2), 'kind': 'broll'})
        a_ix = ix['assets'].get(aid, {})
        official, licence = credit_kind({**c, 'asset': aid}, a_ix)
        made_from = mine_source(pdir / YOURS / aid.split('/', 1)[-1]) if aid.startswith('yours:') else None
        credit = {'item': iid, 'asset': aid, 'title': a_ix.get('title') or c.get('title'), 'url': a_ix.get('url'),
                  'licence': licence, 'clean': [t0, t1],
                  'source_time': used, 'official': official, 'film': film_name(it),
                  'author': a_ix.get('author') or (a_ix.get('channel') if aid.startswith(('dm:', 'ia:')) else None)}
        credit.update(oldsources.credit(a_ix))          # EK-032: an old picture: its museum and its licence's page
        if made_from:                                   # (its place in that source isn't known: a file cut by hand)
            credit.update(made_from, source_time=None, copy=f"{YOURS}/{aid.split('/', 1)[-1]}")
        credits.append(proofpages.credit(pdir, it, credit) if aid.startswith('page:') else maps.credit(pdir, it, credit) if aid.startswith('map:') else credit)
        if not aid.startswith(('yours:', 'page:', 'map:')):
            used = ix['assets'].setdefault(aid, {}).setdefault('used', [])
            used.append({'project': pdir.name, 'item': iid, 'date': datetime.date.today().isoformat()})
            ix['assets'][aid]['in_use'] = True
    assets.save_index(ix)
    edges = []
    if settings().get('clip_edges', True) is not False:  # EK-020: no flash of another shot at a clip's start or end
        from . import clipedges
        edges = clipedges.tidy(pdir, timeline, credits, quiet)
    from . import queries                               # 2.1.0 (011 phase 5): which search found each clip, picked and used
    queries.settle_safe(pdir, picks)
    from . import usestory                              # 2.1.0 (010 phase 4): where each clip went, under which line, why
    usestory.record_safe(pdir, timeline, plan, picks, tl_fps)
    try:                                                # 2.1.0 (010 phase 3): a source that stands in for a gone one
        from . import libraryfirst
        libraryfirst.replaced(pdir, picks)
        from . import lowquality                        # EK-018: a better copy than the library's low-quality one
        for ln in lowquality.better_found(pdir, picks):
            if not quiet:
                print(f'   {ln}')
    except Exception as e:
        if e.__class__.__name__ == 'NotInTests':
            raise
    rings = {}                                          # 1.1.1: each ring's photos, in the order they appear
    for v in timeline['tracks']['V2']:
        if v.get('ring'):
            rings.setdefault(v['ring'], []).append(v)
    for group in rings.values():
        style = next((s for s in ('pile', 'cover') if any(v.get('ring_style') == s for v in group)), 'edge')
        front = next((v['ring_style_cold_open'] for v in group if v.get('ring_style_cold_open')), None)
        if front and front != style:                    # 1.1.4: the hook keeps its own look (timeline.with_cold_open)
            for v, box in zip(group, ring_boxes(len(group), timeline['width'], timeline['height'], front)):
                v['box_cold_open'] = box
        for v, box in zip(group, ring_boxes(len(group), timeline['width'], timeline['height'], style)):
            v['box'] = box
    edges += voiceonly.fill(pdir, timeline, picks, words)     # EK-032 (a voice alone): no second without a picture
    # weak matches: fetched too, for resolve/candidates.otio (drag one in if you like it)
    timeline['candidates'] = []
    waiting = set()                                     # the likely matches really in candidates.otio
    for iid in todo_weak:
        best = guess[iid]['cand']
        it = items[iid]
        dur = float(it.get('dur', 3.0))
        if not best.get('still'):
            best = {**best, 'in': piece_start(best, guess[iid]['in'], guess[iid]['out'], dur)}
        n_media += 1
        mid = f'a{n_media}'
        if best.get('still'):
            timeline['media'][mid] = {'path': best['file'], 'kind': 'still', 'asset': best['asset'], 'fps': None,
                                      'duration': None, 'edit_copy': None}
            s_in, s_out = 0.0, dur
        elif assets.site_of(best['asset'])[0]:
            pth, off, _refused, small = _clip(best['asset'], best['in'], best['in'] + dur, height, draft)
            if not pth:
                continue
            info = probe(str(pth))
            timeline['media'][mid] = {'path': str(pth), 'kind': 'asset', 'asset': best['asset'], 'offset': off,
                                      'fps': info.get('avg_frame_rate'), 'duration': info['duration'], 'edit_copy': None,
                                      'width': info.get('width'), 'height': info.get('height'),
                                      **({'draft': True} if small else {})}
            s_in, s_out = round(best['in'] - off, 3), round(best['in'] - off + dur, 3)
        elif best.get('video') and Path(best['video']).exists():    # 1.1.0: a clip from the owner's link, used in place
            info = probe(str(best['video']))
            timeline['media'][mid] = {'path': str(best['video']), 'kind': 'asset', 'asset': best['asset'],
                                      'fps': info.get('avg_frame_rate'), 'duration': info['duration'], 'edit_copy': None}
            s_in, s_out = round(best['in'], 3), round(best['in'] + dur, 3)
        else:
            continue
        waiting.add(iid)
        timeline['candidates'].append({'media': mid, 'src_in': s_in, 'src_out': s_out,
                                       'name': f"{iid} weak: {best.get('title') or ''}"[:80],
                                       'note': f"{iid} at {fmt_ts(it['at'])}: {it.get('what')} (my best guess, not sure)"})
    for iid, why in moved:
        if items[iid]['type'] in ('proof', 'map'):      # (his face stays: place_lines below says so)
            continue
        todo_missing.append(iid)
        reasons[iid] = f'Found, but not placed: {why}'
    for iid in todo_missing:
        if iid not in reasons and items[iid]['type'] != 'gif_slot':
            tried = ', '.join(sorted({t['source'] for t in (finds.get(iid) or {}).get('tried', [])})) or 'nothing'
            reasons[iid] = f'Nothing found (tried: {tried})'
    for iid in todo_missing:                    # 2.1.0: what the search steps found out, in plain words
        why = (finds.get(iid) or {}).get('diagnosis')
        if why and items[iid]['type'] != 'gif_slot':
            reasons[iid] = (reasons.get(iid) or 'Nothing found') + f'. Why: {why}'
    # markers for what still needs a picture or a GIF
    for iid in sorted(set(todo_missing + todo_weak), key=lambda i: items[i]['at']):
        it = items[iid]
        at = it['at']
        f = int(round(Fraction(at).limit_denominator(100000) * tl_fps))
        gif = it['type'] == 'gif_slot'
        note = (f"GIF: {it.get('describe')}, about {float(it.get('dur', 1.5)):.1f} s ({it.get('reason', '')})" if gif else
                f"I couldn't place: {it.get('what')}. {reasons.get(iid, '')}. Please add {float(it.get('dur', 3)):.1f} s on V2.")
        timeline['markers'].append({'at': round(at, 3), 'frame': f, 'color': 'blue' if gif else 'purple',
                                    'name': f"{iid} {'GIF slot' if gif else 'B-roll needed'}", 'note': note, 'id': iid,
                                    'by': 'broll', 'dur': float(it.get('dur', 1.5 if gif else 3.0)), 'kind': 'broll',
                                    'what': it.get('describe') if gif else it.get('what'),
                                    'waiting': iid in waiting})
    by_frame = {}
    for m in sorted(timeline['markers'], key=lambda m: (m['frame'], m.get('by') == 'broll')):
        f = m['frame']
        while f in by_frame:                            # Resolve keeps one marker per frame
            f += 1
        m['frame'] = f
        by_frame[f] = m
    timeline['markers'] = sorted(by_frame.values(), key=lambda m: m['frame'])
    timeline['broll'] = {'placed': len(timeline['tracks']['V2']), 'missing': len(set(todo_missing)),
                         'weak': len(todo_weak), 'gif_slots': sum(1 for i in set(todo_missing + todo_weak) if items[i]['type'] == 'gif_slot'),
                         'placed_at': datetime.datetime.now().isoformat(timespec='seconds')}
    save_json(pdir / 'timeline.json', timeline)
    write_todo(pdir, items, timeline, finds, sorted(set(todo_missing + todo_weak), key=lambda i: items[i]['at']), reasons, words)
    write_credits(pdir, credits)
    write_candidates(pdir, items, guess)
    if not quiet:
        b = timeline['broll']
        print(f"-> B-roll: {b['placed']} placed on V2, {b['missing'] + b['weak'] - b['gif_slots']} still needed (purple), "
              f"{b['gif_slots']} GIF slot(s) (blue). todo.md and credits.md written.")
        for x in edges:
            print(x)
        for x in proofpages.place_lines(pdir, items.values(), timeline) + maps.place_lines(pdir, items.values(), timeline):      # EK-025, EK-032
            print('   ' + x)
        from . import standins
        if standins.left(timeline):                     # EK-017 phase 2
            print(f'-> {standins.line(timeline)}. Now, in the background: python run.py broll {pdir.name} --sharp; polish and '
                  'the critic can start meanwhile (export waits for the sharp ones)')
        for iid in sorted(i for i, v in guess.items() if v.get('small_gif')):      # EK-019
            print(f"   NOTE {iid}: {guess[iid]['why']}. A purple card for now: look at its sheet and change its pick in "
                  'broll/judge-NN.json: the video, or "no_video": "<why no video there shows it>" next to the GIF')
        from . import pictures
        if pictures.face_line(timeline):                # EK-019: a number, no rule ("There is no strict rule for that")
            print(f'   {pictures.face_line(timeline)}')
        on_v2 = {it.get('plan') for it in timeline['tracks']['V2']}
        for ln in pictures.quarter_lines(pictures.picture_times([it for it in plan['items'] if it['id'] in on_v2]), total,
                                         'placed'):
            print('   ' + ln)
        for note in face_first(timeline) if pictures.share_rule() else []:
            print(f'   NOTE face first: {note}')
        if any(timeline['tracks'].get(k) for k in ('V3', 'V4', 'V5', 'V6', 'A2', 'A3')) or timeline.get('zooms'):
            print(f'-> the finishing touches were laid on the old B-roll: python run.py polish {pdir.name} --build')
        print(f'next: python run.py storyboard {pdir.name}  (the stills, before Resolve), then export and resolve'
              if settings().get('storyboard', True) else
              f'next: python run.py export {pdir.name}  and  python run.py resolve {pdir.name}  (render: only when the '
              'owner asks to save the video)')
    return timeline


def search_phrase(it):
    """1.2.0: words to look for an item by hand: who it shows and the film, else the start of what it shows."""
    if it.get('type') == 'gif_slot':
        return it.get('gif_search') or ' '.join(x for x in (it.get('emotion'), 'reaction') if x) or it.get('describe', '')
    ch, actor = who_of(it)
    subj = it.get('subject') or {}
    film = subj.get('title') if subj.get('type') in ('reviewed_film', 'referenced_film') else None
    q = ' '.join(x for x in (ch or actor, film) if x)
    if not q:
        q = ' '.join(re.split(r'[:,(]', it.get('what') or '')[0].split()[:8])
    return ' '.join(q.split())


def search_links(it):
    """1.2.0: ready searches for an item not found (the owner finds the rarest clips himself, "with effort"): YouTube,
    GIPHY, posts with videos on X, Google Images. The one he likes: a link to Claude, or a file into mine/."""
    from urllib.parse import quote, quote_plus
    q = search_phrase(it)
    if not q:
        return ''
    scene = q if it.get('type') == 'gif_slot' else f'{q} scene'
    return (f'Search: [YouTube](https://www.youtube.com/results?search_query={quote_plus(scene)}) · '
            f'[GIPHY](https://giphy.com/search/{quote("-".join(q.split()))}) · '
            f'[X](https://x.com/search?q={quote_plus(q)}&f=media) · '
            f'[Google Images](https://www.google.com/search?tbm=isch&q={quote_plus(q)})')


def write_todo(pdir, items, timeline, finds, todo, reasons, words):
    gif = [i for i in todo if items[i]['type'] == 'gif_slot']
    pics = [i for i in todo if i not in gif]
    from fractions import Fraction
    co = timeline.get('cold_open') or {}                # 1.1.0: times as in Resolve, where a cold open plays first
    from .timeline import front_frames
    shift = float(front_frames(timeline)) / float(Fraction(timeline['fps'])) if co and timeline.get('fps') else 0.0
    L = [f"# To do by hand: {pdir.name} (Phase 3, {datetime.date.today().isoformat()})", '',
         f"{len(pics)} picture(s) still needed, {len(gif)} GIF slot(s). Each line also has a marker in Resolve.",
         'Times: in Resolve, with the cold open in front (raw recording).' if shift else
         'Times: clean video (raw recording).', '']
    if pics:
        L.append('## B-roll I couldn\'t place (purple markers)')
        L.append(f'Have one yourself? Put it into `{YOURS}/` named after its marker (`{pics[0]}.mp4`, `.jpg` or `.png`), '
                 'then run `broll --place`: it goes in by itself. Found one online (the search links below)? Give Claude '
                 'the link: it searches inside it for the moment.')
        L.append('')
        for i in pics:
            it = items[i]
            raw = (it.get('anchor') or {}).get('src', 0)
            extra = f' {reasons[i]}.' if reasons.get(i) else ''
            gp = generation_prompt(it, timeline.get('width') or 1920, timeline.get('height') or 1080)
            if gp:
                extra += f' Or make it with an AI video tool: "{gp}"'
            L.append(f"- [ ] {i} at {fmt_ts(it['at'] + shift)} (raw {fmt_ts(raw)}), {float(it.get('dur', 3)):.1f} s"
                     f"{', must-have' if it.get('priority') == 1 else ''}: {it.get('what')}.{extra}")
            if (it.get('subject') or {}).get('type') in ('reviewed_film', 'referenced_film', 'person') and search_links(it):
                L.append(f'  {search_links(it)}')
        L.append('')
    if gif:
        L.append('## GIF slots (blue markers)')
        for i in gif:
            it = items[i]
            L.append(f"- [ ] {i} at {fmt_ts(it['at'] + shift)}, {float(it.get('dur', 1.5)):.1f} s: {it.get('describe')} ({it.get('reason', '')}).")
            if search_links(it):
                L.append(f'  {search_links(it)}')
        L.append('')
    from .proofpages import todo_lines                  # EK-025: the facts whose page is not shown
    L += todo_lines(pdir, items.values(), timeline, shift)
    from .maps import todo_lines as map_lines           # EK-032: the maps that are not drawn
    L += map_lines(pdir, items.values(), timeline, shift)
    (pdir / 'todo.md').write_text('\n'.join(L) + '\n', encoding='utf-8')


def film_name(item):
    """'Marriage Story (2019)' for an item that shows a film, else None."""
    subj = item.get('subject') or {}
    if subj.get('type') not in ('reviewed_film', 'referenced_film') or not subj.get('title'):
        return None
    return f"{subj['title']} ({subj['year']})" if subj.get('year') else subj['title']


def _fan(c):
    """A fan-made source (fan art, a fan edit, a concept or AI picture), by its title."""
    from .assets import FAN_MADE
    return not c.get('official') and (bool(c.get('fan')) or bool(FAN_MADE.search(c.get('title') or '')))


def credit_kind(c, a_ix):
    """1.1.2: (official, licence) of a placed clip for credits.md. A linked video from an official channel (Marvel's
    trailer, DC's own scene) is official, as the search would have found it; it was 'the owner's link: copyright
    unclear' with a warning."""
    from .assets import OFFICIAL_LICENCE, is_official
    licence = a_ix.get('licence') or c.get('licence', 'unknown')
    official = bool(c.get('official')) or (str(c.get('asset', '')).startswith(('yt:', 'dm:', 'ia:'))
                                           and is_official(a_ix.get('channel'), None))
    if official and licence.startswith(("the owner's link", 'a link the researcher found')):
        licence = OFFICIAL_LICENCE
    return official, licence


def _source_kind(c):
    kind = 'official' if c.get('official') else 'NOT official, fan-made' if _fan(c) else 'NOT official'
    if c.get('old'):                            # EK-032: a museum's picture
        return 'an old picture'
    if c.get('fresh'):                          # EK-024: beside the library's clips
        return f"{c['fresh']} ({kind})"
    if is_gif(c):
        site = c.get('site') or 'GIPHY'
        kind = f'a GIF on {site}, {"from an official account" if c.get("official") else "NOT official, fan-made" if _fan(c) else "NOT official"}'
    if c.get('given'):
        return f"THE OWNER'S OWN LINK ({kind})"
    return f'found by the researcher ({kind})' if c.get('found') else kind


def _quality(c, ix):
    """The source's quality for the judge: its height (1.1.0) and, 1.2.0, sharp or soft and a watermark's corner
    ("| 1080p, sharp, a mark top-right"): between two right shots it prefers the clean, sharp one."""
    from .quality import words
    a = ix.get('assets', {}).get(c.get('asset')) or {}
    q = {**(a.get('quality') or {}), **(c.get('q') or {})}
    q['height'] = q.get('height') or a.get('height')
    w = words(q)
    small = f" | SMALL GIF ({c['small']} lines): only when no video here shows the moment; then say why in \"no_video\"" \
        if c.get('small') else ''
    return (f' | {w}' if w else '') + small + (f" | LOW QUALITY, from your library ({c['low']}): only if nothing better" if c.get('low') else '')


def write_credits(pdir, credits):
    L = [f'# Credits: {pdir.name}', '', 'Every clip and picture placed by EditKaro (Phase 3). Studio footage is '
         'copyright of its owner, used in short pieces for review and commentary (see docs/assets-and-copyright.md).', '']
    for c in sorted(credits, key=lambda x: x['clean'][0]):
        src = f" (source {fmt_ts(c['source_time'][0])}-{fmt_ts(c['source_time'][1])})" if c.get('source_time') else ''
        L.append(f"- {c['item']} at {fmt_ts(c['clean'][0])}-{fmt_ts(c['clean'][1])}: {c['title']}{src}"
                 f"{' — ' + c['author'] if c.get('author') else ''}. {c['licence']}. {c.get('url') or ''}"
                 f"{' (your copy: ' + c['copy'] + ')' if c.get('copy') else ''}"
                 + ('' if c.get('official') or c.get('old') or c['asset'].startswith(('wikimedia', 'pexels', 'pixabay', 'mine'))
                    else ' (a GIF on GIPHY, not official)' if c['asset'].startswith('giphy:')
                    else ' (a fan-made GIF on Tumblr, not official)' if c['asset'].startswith('tumblr:')
                    else ' (a GIF on KLIPY, not official)' if c['asset'].startswith('klipy:')
                    else ' (fan-made, not official)' if _fan(c) else ' (WARNING: not an official source)'))
    L += ['', '## For the video description', '']
    films = []                                          # the films by name, in the order they appear
    for c in sorted(credits, key=lambda x: x['clean'][0]):
        name = c.get('film') or (c['title'] if c['asset'].startswith(('yt:', 'dm:', 'ia:')) else None)
        if name and name not in films:
            films.append(name)
    pics = sorted({c.get('author') + ', ' + c['licence'] for c in credits if c['asset'].startswith('wikimedia') and c.get('author')
                   and not c.get('old')})
    if films:
        L.append('Clips used for review and commentary: ' + ', '.join(films) + '. All rights belong to their owners.')
    if pics:
        L.append('Pictures: ' + '; '.join(pics) + ' (Wikimedia Commons).')
    if any(c['asset'].startswith('giphy:') for c in credits):
        L.append('GIFs via GIPHY.')
    if any(c['asset'].startswith('klipy:') for c in credits):
        L.append('GIFs via KLIPY.')
    for pre, site in (('dm:', 'Dailymotion'), ('ia:', 'the Internet Archive')):     # 2.1.0 (vision 012 phase 3)
        owners = sorted({c.get('author') for c in credits if c['asset'].startswith(pre) and c.get('author')})
        if any(c['asset'].startswith(pre) for c in credits):
            L.append(f'Some clips from {site}' + (': ' + ', '.join(owners) if owners else '') + '.')
    blogs = sorted({c.get('author') for c in credits if c['asset'].startswith('tumblr:') and c.get('author')})
    if blogs:
        L.append('GIFs from Tumblr blogs: ' + ', '.join(blogs) + '.')
    from .oldsources import description_lines as old_pictures     # EK-032: one line for each picture whose licence asks for it
    L += old_pictures(credits)
    from .maps import description_lines as map_sources   # EK-032: the borders' licence asks for its line
    L += map_sources(credits)
    from .proofpages import description_lines           # EK-025: the pages shown as proof
    L += description_lines(credits)
    (pdir / 'credits.md').write_text('\n'.join(L) + '\n', encoding='utf-8')


def write_candidates(pdir, items, guess):
    save_json(pdir / 'broll' / 'candidates.json',
              {i: {'at': items[i]['at'], 'dur': items[i].get('dur', 3.0), 'best': g['cand'], 'state': g['state'],
                   'why': g.get('why', '')} for i, g in guess.items()})


def library_report(clean_it=False):
    """broll --library [--clean]: 010: what the library holds is `python run.py library` (this is the same)."""
    from . import assets, library
    if clean_it:
        gone = assets.clean()
        print(f'-> removed the files of {len(gone)} item(s) (what was learned about them stays in the library)')
    library.report()


def backup_library():
    """010: a copy of the library's database before a `broll` step changes it (the search, --place; the last 5
    kept). A copy that can't be made (a full disk) is said, never a stop."""
    from . import library
    try:
        library.backup()
    except library.NotInTests:
        raise
    except Exception as e:                       # (a full disk, sqlite3.Error)
        print(f'   ! no copy of the B-roll library this time ({e}); the edit goes on', flush=True)


def library_size_note():
    """010 phase 2: past settings "asset_cache_gb" the library says so in one line and suggests `library --clean` (which
    lists first and asks). Nothing is deleted here."""
    from . import assets
    try:
        limit = float(settings().get('asset_cache_gb', 30))
        size = assets.size_gb()
        if size > limit:
            print(f'   ! the B-roll downloads take {size:.1f} GB (the limit is {limit:g} GB): '
                  f'python run.py library --clean shows what could go (it asks first; what was learned stays)', flush=True)
    except OSError:
        pass


def research_mode(pdir):
    from . import research
    return research.mode(pdir)


def research_inputs(pdir, again=False):
    """1.5.0: broll --research: the researchers' inputs (one per few subjects), unless the research is "quick"."""
    from . import research
    if research.mode(pdir) == 'quick':
        print(f'-> quick B-roll ("research": "quick"): no researchers. Next: python run.py broll {pdir.name}')
        return []
    plan, problems = check_plan(pdir, quiet=True)
    if problems:
        die('the plan has problems: python run.py broll ' + pdir.name + ' --check')
    from . import libraryfirst
    if research.mode(pdir) == 'library':                  # EK-048
        k, n = libraryfirst.without_researchers(pdir, again)
        print(f'-> no researchers in this video ({modes.why(pdir, "research")}): the library first'
              + (f' (it covers {k} of {n} people and films)' if n else '') + f', then the search steps. Next: python run.py broll {pdir.name}')
        return []
    paths = research.write_inputs(pdir, again=again)
    skipped = sorted(libraryfirst.skipped_keys(pdir)) if libraryfirst.on() else []
    if skipped:
        print(f'-> the library covers every place of {len(skipped)} subject(s) ({", ".join(skipped)}): no web research for '
              'them (settings "library_first": false = research everyone)')
    if not paths:
        print('-> no researchers needed' + (' (the library has it all)' if skipped else ': no place shows a film, a show or a person')
              + f'. Next: python run.py broll {pdir.name}')
        return []
    n = len(research.subjects(pdir)) - len(skipped)
    print(f'-> {n} subject(s), {len(paths)} researcher input(s): '
          + ', '.join(str(x.relative_to(pdir)) for x in paths)
          + '\nnext: one editkaro-broll-researcher helper per file (all at once), then  python run.py broll '
          f'{pdir.name} --research --check')
    return paths


def list_steps(pdir):
    """2.1.0: `broll <project> --steps`: no search, no download: every place's need and the steps its search would take
    (the later steps depend on how the first ones do: too broad / too narrow)."""
    from . import searchsteps as ss
    plan, problems = check_plan(pdir, quiet=True)
    for p in problems:
        print('   PROBLEM ' + p)
    if not steps_on():
        print('-> settings "search_steps" is false: the searches are as before 2.1.0 (this list is what they would be)')
    film = film_of(plan, load_json(pdir / 'project.json', {}))
    n = 0
    for it in plan['items']:
        need = it.get('need')
        if it.get('dropped') or not isinstance(need, dict) or ss.check_need(need):
            continue
        own, trailers = _queries(it, film)
        st = (it.get('subject') or {}).get('type')
        order = own + trailers if st != 'reviewed_film' else trailers + own
        n += 1
        print(f"{it['id']} {it.get('what') or ''}"[:150])
        from . import queries
        worked, failed = queries.memory_for(need, 'youtube', pdir.name)
        for ln in ss.preview_lines(it, need, own=order, worked=worked, failed=[q for q in failed if q not in worked]):
            print(ln)
    print(f'-> {n} place(s) with a need. The search runs at most {int(settings().get("search_steps_max", 6) or 6)} '
          'steps a place, and stops at the first with enough (2 results naming everyone).')
    from . import youtube                       # EK-017: how long the search would take, and a login file that is dead
    print('\n'.join(x for x in (search_time(pdir, plan), youtube.look_at_login()) if x))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--plan', action='store_true', help='face check and the planner input')
    ap.add_argument('--research', action='store_true',
                    help='1.5.0: the researchers\' inputs (with --check: check their answers; with --again: new inputs)')
    ap.add_argument('--check', action='store_true', help='check plan.json')
    ap.add_argument('--place', action='store_true', help='lay the chosen B-roll on V2, markers, todo.md, credits.md')
    ap.add_argument('--draft', action='store_true',
                    help='EK-017: with --place: the small copies stand in for the sharp clips, so polish and the critic can '
                         'start at once (then --sharp, in the background)')
    ap.add_argument('--sharp', action='store_true',
                    help='EK-017: after --place --draft: fetch the sharp clips and put them in their places')
    ap.add_argument('--library', action='store_true', help='the asset library (python run.py library)')
    ap.add_argument('--clean', action='store_true', help='--library: remove expired and over-the-limit items')
    ap.add_argument('--again', nargs='?', const='all', metavar='P6,P8',
                    help='search these items again (all without a list); the judges then look again')
    ap.add_argument('--look', metavar='P14',
                    help='no new search: the judges look through the whole of these items\' best official or linked '
                         'video, every shot (a scene you know is in it, but not found)')
    ap.add_argument('--sketch', action='store_true',
                    help='2.1.0: no search: every planned picture as a purple card in its place on V2, for the '
                         'storyboard before B-roll')
    ap.add_argument('--steps', action='store_true',
                    help='2.1.0: no search: every place\'s need (who, doing what, where) and the search steps it would take')
    ap.add_argument('--hunt', action='store_true',
                    help='2.1.0: the GIF hunt for places still empty: the helpers\' inputs (with --check: check their '
                         'answers; with answers there: fetch the pages and add the GIFs)')
    ap.add_argument('--dry', action='store_true',
                    help='2.1.0: with --research: no helpers, no downloads: what the library already covers and what would '
                         'still be searched')
    ap.add_argument('--turned-down', action='store_true', dest='turned_down',
                    help='2.1.0: the places whose library moments the judges turned down are searched on the internet '
                         'now (then the judges look at the new sheets)')
    ap.add_argument('--fresh', action='store_true',
                    help='EK-024: "fresh footage": every title of this video is checked for newer official videos now, then '
                         'the search (--dry: only shown, nothing fetched)')
    ap.add_argument('--anyway', action='store_true',
                    help='2.1.0: search (or research) before the storyboard before B-roll got his yes')
    a = ap.parse_args()
    if a.library:
        library_report(a.clean)
        return
    if not a.project:
        die('which project? python run.py broll <project> --plan')
    pdir = project_dir(a.project)
    searching = (not (a.plan or a.check or a.place or a.sharp or a.look or a.sketch or a.steps or a.hunt)
                 or (a.research and not a.check and not a.dry)) and not (a.fresh and a.dry)
    if searching and not a.anyway:                      # 2.1.0: a full edit shows him the places first
        from .firstboard import gate
        why = gate(pdir)
        if why:
            die(why)
    if (searching or a.plan) and not a.anyway:          # EK-027: he asked for a length: his list first
        from .shorten import waiting
        why = waiting(pdir)
        if why:
            die(why)
    if a.research:
        from . import libraryfirst, research
        if a.dry:
            libraryfirst.dry_run(pdir)
        elif a.check:
            problems, _ = research.check(pdir)
            if not problems:
                research.check_links(pdir)                 # 2.1.0 (vision 009): every link looked at once, the dead dropped
            if not problems and libraryfirst.on():
                libraryfirst.record_subjects(pdir)         # 2.1.0 (010 phase 3): the answers kept for every later video
                kept = libraryfirst.keep_answers(pdir)
                if kept:
                    print(f'-> {kept} answer(s) kept in the B-roll library for later videos')
        else:
            research_inputs(pdir, again=a.again is not None)
    elif a.fresh:
        from . import fresh
        if fresh.now(pdir, dry=a.dry) and not a.dry:
            search_all(pdir)
    elif a.hunt and not a.check and research_mode(pdir) == 'library':        # EK-048: its helpers are the researchers
        print(f'-> no GIF hunt in this video ({modes.why(pdir, "research")}): what the search found stays')
    elif a.hunt:
        from . import gifhunt
        gifhunt.check(pdir) if a.check else gifhunt.run(pdir)
    elif a.plan:
        plan_input(pdir)
    elif a.check:
        check_plan(pdir)
    elif a.place:
        place(pdir, draft=a.draft)
    elif a.sharp:
        from . import standins
        if standins.sharpen(pdir):
            sys.exit(1)
    elif a.steps:
        list_steps(pdir)
    elif a.sketch:
        from .firstboard import sketch
        sketch(pdir)
    elif a.look:
        look_again(pdir, [x.strip().upper() for x in a.look.split(',') if x.strip()])
    elif a.turned_down:
        from . import libraryfirst
        ids = libraryfirst.turned_down(pdir)
        if not ids:
            print('-> no place had its library moments turned down by the judges (nothing to search again)')
        else:
            print(f'-> the judges turned the library moments down for {", ".join(ids)}: searching them on the internet now')
            libraryfirst.mark_turned_down(pdir, ids)
            search_all(pdir, again=ids, thorough=False)
    else:
        again = a.again if a.again in (None, 'all') else [x.strip().upper() for x in a.again.split(',') if x.strip()]
        search_all(pdir, again=again)


if __name__ == '__main__':
    main()
