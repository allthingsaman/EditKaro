"""Step 4: check Claude's decisions (cut.json) and build the clean timeline.

    python run.py cut <project> --check     check cut.json: prints every problem, cuts nothing
    python run.py cut <project>             build timeline.json and review.md (refuses while there are problems)
    python run.py cut <project> --merge     join the helper agents' takes-parts/part-NN.json into cut.json first

What the check looks at:
  * every group in takes.json is decided; every take label and range exists and makes sense;
  * nothing kept is also removed (a decision that keeps B must not remove B);
  * 2.1.0 "SAID ONCE" at the edges: even when most of a removal is said again, two words in a row among its first (or
    last) 3 that nothing kept within 20 seconds says are named and the removal stops (move its edge past them, or
    "edge_ok": "<why>"; "said_once_ok" does not silence this one);
  * "SAID ONCE" protection: a removal may not take out words that are not said again (nearly the same)
    somewhere that stays, within the retake window. When that is on purpose (you talking to yourself,
    setup chatter), the decision must say why: "said_once_ok": "<why>" (extra_removals: their reason).
    A wrong removal is worse than a missed one: you can delete a leftover in Resolve in a second, but a
    lost line you may never notice.

Building: the removals are snapped to whole words (a word half inside a removal goes, the rest stay
whole), long pauses are shortened (settings max_pause / pad), the dead air before the first and
after the last word goes, every edge is snapped to the frame grid, and every join gets a short sound
fade so nothing clicks. Then:
  timeline.json   the clean timeline (docs/architecture.md describes it)
  review.md       every removal, numbered (#1, #2 ...), unsure ones first: `keep` and `remove` use these numbers
"""
import argparse
import difflib
import json
import shutil
import sys
from datetime import datetime
from fractions import Fraction

from .common import (die, fmt_ts, is_filler, is_sentence_end, load_json, norm_token, project_dir, rate, rate_str, save_json, settings,
                     sound_key)
from . import timeline as tl

TIMELINE_V = 1
SAID_ONCE_COVER = 0.60    # share of a removal's words (by sound, in order) that must be found again in
                          # what stays nearby, for it to count as "said again"
SAID_ONCE_SMALL = 2       # a removal of at most this many real words (a stutter) needs no check
EDGE_WORDS = 3            # 2.1.0: of a removal's first (and last) 3 real words, two in a row that nothing says again ...
EDGE_NEAR_S = 20.0        # ... within this many seconds of the removal are named and stop it ...
EDGE_SKIP = ('cue', 'instruction', 'manual', 'opening', 'dead air', 'unclear', 'lone word')   # ... except these removals
EDGE_HEAD_S = 20.0        # ... and the setup chatter in the first and last 20 seconds of the recording
LONG_REMOVAL_S = 60.0     # a single removal longer than this gets a warning (check it)
SHORTER = 'shorter'       # EK-027: what the owner let go to make the video shorter (shorten.py)
SAMPLE_RATE = 48000
COLORS = {'removal': 'red', 'unsure': 'yellow', 'gif': 'blue', 'broll': 'purple'}   # the meaning of each colour


# ---------------------------------------------------------------- reading the decisions

def load_cut(pdir):
    path = pdir / 'cut.json'
    if not path.exists():
        return None, [f'no cut.json in {pdir.name}: Claude writes it after reading takes.txt (see the edit-video skill)']
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as e:
        return None, [f'cut.json is not valid JSON: {e}']
    if not isinstance(data, dict):
        return None, ['cut.json must be an object with "decisions"']
    return data, []


def parse_range(x, total):
    """[a, b] in recording seconds -> (a, b) or None."""
    try:
        a, b = float(x[0]), float(x[1])
    except (TypeError, ValueError, IndexError):
        return None
    if not (0 <= a < b <= total + 0.5):
        return None
    return a, min(b, total)


def cue_keys():
    from .takes import load_cues
    return {k for cue in load_cues() for k in cue}


def removals_of(cut, takes, total):
    """Every removal the decisions ask for, with where it came from. -> (removals, errors, warnings).
    A removal: {range, kind, group, label, reason, sure, said_once_ok, text}."""
    groups = {g['id']: g for g in takes.get('groups', [])}
    out, errors, warns = [], [], []
    decided = set()
    for d in cut.get('decisions') or []:
        gid = d.get('group')
        g = groups.get(gid)
        if not g:
            errors.append(f'decision for {gid!r}: there is no such group in takes.json')
            continue
        if gid in decided:
            errors.append(f'{gid} is decided twice')
        decided.add(gid)
        if 'sure' not in d:
            warns.append(f'{gid}: no "sure" given (taken as sure)')
        keep, remove = d.get('keep'), d.get('remove')
        labels = {**g.get('takes', {}), **g.get('options', {})}
        if keep not in (None, 'all') and not isinstance(keep, list):
            errors.append(f'{gid}: "keep" must be a list of take labels (or "all")')
            continue
        for lb in keep if isinstance(keep, list) else []:
            if lb not in g.get('takes', {}):
                errors.append(f'{gid}: keeps take {lb!r}, which the group does not have ({", ".join(g["takes"]) or "no takes"})')
        items = []
        if remove is not None:
            for x in remove if isinstance(remove, list) else [remove]:
                if isinstance(x, str):
                    if x not in labels:
                        errors.append(f'{gid}: removes {x!r}, which the group does not have ({", ".join(labels) or "-"})')
                        continue
                    items.append((x, labels[x]['range']))
                else:
                    r = parse_range(x, total)
                    if not r:
                        errors.append(f'{gid}: remove range {x!r} is not [start, end] inside the recording')
                        continue
                    items.append((None, list(r)))
        elif isinstance(keep, list) and g.get('takes'):
            items = [(lb, t['range']) for lb, t in g['takes'].items() if lb not in keep]
        kept_ranges = [t['range'] for lb, t in g.get('takes', {}).items() if isinstance(keep, list) and lb in keep]
        again = None
        if g['kind'] == 'THOUGHT' and items:
            # EK-019: other words, so "said again" can't be counted: Claude read both, says why, and one of them stays
            gone = {lb for lb, _ in items if lb}
            stay = [t for lb, t in g['takes'].items() if lb not in gone]
            if not (d.get('reason') or '').strip():
                errors.append(f'{gid}: give a reason (which take says it, and what)')
            if stay and gone:
                again = f"the same thought is said at {fmt_ts(stay[-1]['range'][0])}"
        for lb, r in items:
            for kr in kept_ranges:
                ov = tl.overlap(r[0], r[1], kr[0], kr[1])
                if ov >= 0.5 * (kr[1] - kr[0]):
                    errors.append(f'{gid}: removes {lb or r} but also keeps a take there ({fmt_ts(kr[0])}): '
                                  'remove only the takes that go')
            out.append({'range': [float(r[0]), float(r[1])], 'kind': g['kind'].lower(), 'group': gid, 'label': lb,
                        'reason': d.get('reason', ''), 'sure': bool(d.get('sure', True)),
                        'edge_ok': d.get('edge_ok') or (again if lb else None),
                        'said_once_ok': d.get('said_once_ok') or (again if lb else None) or ('an instruction to the editor'
                                                                   if g['kind'] == 'INSTRUCTION' and lb == 'X' else None)})
        if not items and d.get('sure') is False:
            out.append({'range': list(g['range']), 'kind': 'unsure-kept', 'group': gid, 'label': None,
                        'reason': d.get('reason', ''), 'sure': False, 'keep_only': True})
    left = [gid for gid, g in groups.items() if gid not in decided and g['kind'] == 'THOUGHT']
    if left:                                             # an offer, never a must: an old cut.json still builds
        warns.append(f"{len(left)} thought(s) maybe said twice, not decided: {', '.join(left[:15])}{' ...' if len(left) > 15 else ''}"
                     ' (they stay whole)')
    missing = [gid for gid in groups if gid not in decided and gid not in left]
    if missing and takes.get('game'):                    # EK-028: live talk repeats itself; what isn't decided stays whole
        warns.append(f"{len(missing)} group(s) not decided: {', '.join(missing[:15])} (live talk: they stay whole)")
        missing = []
    if missing:
        errors.append(f'{len(missing)} group(s) not decided: {", ".join(missing[:15])}'
                      + (' ...' if len(missing) > 15 else '') + ' (decide every group; "keep": "all" leaves one as it is)')
    for k, x in enumerate(cut.get('extra_removals') or []):
        r = parse_range(x.get('range') if isinstance(x, dict) else None, total)
        if not r:
            errors.append(f'extra_removals[{k}]: "range" must be [start, end] inside the recording')
            continue
        if not (x.get('reason') or '').strip():
            errors.append(f'extra_removals[{k}] {fmt_ts(r[0])}: give a reason (why it goes)')
        out.append({'range': list(r), 'kind': SHORTER if x.get('by') == 'shorten' else 'extra', 'group': None, 'label': None,
                    'reason': x.get('reason', ''),
                    'sure': bool(x.get('sure', True)), 'said_once_ok': x.get('reason') or None,
                    'edge_ok': x.get('edge_ok')})
    op = cut.get('opening') or {}
    if op.get('kind') == 'start_at':                   # you chose to open on a later line: the warm-up before it goes
        at = float(op.get('at') or 0)
        if 0.5 < at < total:
            out.append({'range': [0.0, round(at - 0.05, 3)], 'kind': 'opening', 'group': None, 'label': None,
                        'reason': f"you chose to open at {op.get('line')}", 'sure': True,
                        'said_once_ok': f"you chose to open at {op.get('line')}"})
        else:
            errors.append(f'opening: "at" {at} is not inside the recording')
    elif op and op.get('kind') not in ('as_recorded', 'cold_open'):
        errors.append(f"opening: unknown kind {op.get('kind')!r} (as_recorded, start_at or cold_open)")
    if op.get('kind') == 'cold_open' and op.get('tail') is not None:   # 1.1.4: a bit played only at the cold open's end
        t = op['tail']
        if not (isinstance(t, (list, tuple)) and len(t) == 2 and all(isinstance(v, (int, float)) for v in t)
                and 0 <= t[0] < t[1] <= total and t[1] - t[0] <= 10):
            errors.append('opening: "tail" must be [from, to] in the recording (seconds, at most 10 s): what plays at '
                          'the end of the cold open only, even if it is cut from the video (a fumble that is funny there)')
    if op.get('kind') == 'cold_open' and op.get('parts') is not None:  # several hook lines, one after another
        ps = op['parts'] if isinstance(op['parts'], list) else []
        if not ps or not all(isinstance(p, dict) and parse_range(p.get('range'), total) for p in ps):
            errors.append('opening: "parts" must be a list of {"from": "L12", "to": "L12", "range": [start, end]} '
                          '(recording seconds), in the order they play')
        for p in ps:
            from .teaser import place_wish, words_wish
            if isinstance(p, dict):
                errors += [e for e in (words_wish(p.get('words')), place_wish(p.get('words_at'))) if e]
            t = parse_range(p.get('tail'), total) if isinstance(p, dict) and p.get('tail') is not None else (0, 1)
            if not t or t[1] - t[0] > 10:
                errors.append(f'opening: the "tail" of {p.get("from")} must be [from, to] in the recording (seconds, at '
                              'most 10 s): what plays after that line in the opening only, even if the video has it cut')
    if op.get('kind') == 'cold_open':
        from .teaser import problems as look_problems
        errors += look_problems(op.get('look'))
    for k, x in enumerate(cut.get('manual_removals') or []):
        r = parse_range(x.get('range'), total)
        if not r:
            errors.append(f'manual_removals[{k}]: bad range')
            continue
        out.append({'range': list(r), 'kind': 'manual', 'group': None, 'label': None,
                    'reason': x.get('reason', 'removed by hand'), 'sure': True, 'said_once_ok': 'removed by hand'})
    for k, x in enumerate(cut.get('keep_pauses') or []):
        if not parse_range(x.get('range') if isinstance(x, dict) else None, total):
            errors.append(f'keep_pauses[{k}]: "range" must be [start, end] inside the recording')
    return out, errors, warns


def is_restored(r, restored):
    """A removal the owner brought back with `keep`."""
    a, b = r['range']
    return any(tl.overlap(a, b, x['range'][0], x['range'][1]) >= 0.5 * max(1e-3, b - a) for x in restored or [])


# ---------------------------------------------------------------- "said once" protection

def must_cover(words, idx, cues):
    """The words of a removal that need to be said again elsewhere: real words, not fillers, not cue
    words ("phir se", "wait"), not words the recogniser was unsure of."""
    out = []
    for i in idx:
        w = words[i]
        t = norm_token(w['w'])
        if not t or is_filler(w) or w.get('unsure') or w.get('p', 1.0) < 0.3:
            continue
        k = sound_key(t)
        if k and k not in cues:
            out.append(k)
    return out


def coverage(need, kept_keys):
    """Share of `need` (in order) found again in a stretch of kept words: the best window."""
    if not need:
        return 1.0
    n = len(need)
    width = 2 * n + 4
    best = 0
    for s in range(0, max(1, len(kept_keys) - width + 1), max(1, n // 2)):
        win = kept_keys[s:s + width]
        sm = difflib.SequenceMatcher(None, need, win, autojunk=False)
        best = max(best, sum(m.size for m in sm.get_matching_blocks()))
        if best == n:
            break
    return best / n


def said_once(words, removals, window, cues):
    """For each removal (index): (share said again, the words that need it). The kept words are those
    no active removal takes out."""
    gone = tl.removed_mask(words, [r['range'] for r in removals if not r.get('keep_only')])
    keys = [sound_key(norm_token(w['w'])) for w in words]
    starts = [w['s'] for w in words]
    out = {}
    for k, r in enumerate(removals):
        if r.get('keep_only'):
            continue
        a, b = r['range']
        lo, hi = tl.word_range(words, a, b, starts)
        idx = [i for i in range(lo, hi) if gone[i] and
               tl.overlap(words[i]['s'], words[i]['e'], a, b) >= 0.5 * max(1e-3, words[i]['e'] - words[i]['s'])]
        need = must_cover(words, idx, cues)
        if len(need) <= SAID_ONCE_SMALL:
            out[k] = (1.0, need)
            continue
        lo, hi = tl.word_range(words, a - window, b + window, starts)
        near = [keys[i] for i in range(lo, hi) if not gone[i] and keys[i]]
        out[k] = (coverage(need, near), need)
    return out


def edge_lost(words, removals, cues, total):
    """2.1.0: a removal that is mostly said again can still start (or end) with words said nowhere close by ("Mujhe
    chaahie kyonki ..." before a take that goes on "Kyonki ..."): two real words in a row among its first 3 (or last 3,
    when it ends a sentence the speech model was sure of) that nothing kept within EDGE_NEAR_S seconds says, not even
    one of them. -> {index: (first word, second word, 'start' | 'end')}"""
    gone = tl.removed_mask(words, [r['range'] for r in removals if not r.get('keep_only')])
    keys = [sound_key(norm_token(w['w'])) for w in words]
    starts = [w['s'] for w in words]
    out = {}
    for k, r in enumerate(removals):
        if r.get('keep_only') or r['kind'] in EDGE_SKIP or (r.get('edge_ok') or '').strip():
            continue
        a, b = r['range']
        if b < words[0]['s'] + EDGE_HEAD_S or a > total - EDGE_HEAD_S:
            continue
        lo, hi = tl.word_range(words, a, b, starts)
        real = [i for i in range(lo, hi) if gone[i] and
                tl.overlap(words[i]['s'], words[i]['e'], a, b) >= 0.5 * max(1e-3, words[i]['e'] - words[i]['s'])
                and must_cover(words, [i], cues)]
        if len(real) < 2:
            continue
        lo, hi = tl.word_range(words, a - EDGE_NEAR_S, b + EDGE_NEAR_S, starts)
        near = {keys[i] for i in range(lo, hi) if not gone[i] and keys[i]}
        last = words[real[-1]]
        ends_well = is_sentence_end(last['w']) and last.get('p', 1.0) >= 0.6
        for side, group in (('start', real[:EDGE_WORDS]), ('end', real[-EDGE_WORDS:] if ends_well else [])):
            for p, q in zip(group, group[1:]):
                if keys[p] not in near and keys[q] not in near:
                    out[k] = (p, q, side)
                    break
            if k in out:
                break
    return out


def check(pdir, project, words, takes, cut, cfg):
    """-> (removals, errors, warnings) for cut.json."""
    total = project.get('duration') or words[-1]['e']
    removals, errors, warns = removals_of(cut, takes, total)
    from . import gamecut                                # EK-028: a gaming video's quiet stretches ([] for every other one)
    errors += gamecut.problems(takes, cut)
    removals += gamecut.removals(takes, cut)
    restored = cut.get('restored') or []
    active = [r for r in removals if not is_restored(r, restored)]
    cues = cue_keys()
    # EK-027: the takes were decided for the whole video, so they are checked against it: a retake whose good take he let go
    # for the length was still said again; what he let go himself (his yes to the list) needs no "said once"
    active = [r for r in active if r['kind'] != SHORTER]
    cov = said_once(words, active, float(cfg.get('retake_window', 180)), cues)
    edges = edge_lost(words, active, cues, total)
    for k, r in enumerate(active):
        if r.get('keep_only'):
            continue
        share, need = cov.get(k, (1.0, []))
        r['said_again'] = round(share, 2)
        a, b = r['range']
        if share < SAID_ONCE_COVER and not (r.get('said_once_ok') or '').strip():
            text = ' '.join(w['w'] for w in words if w['s'] >= a - 0.05 and w['e'] <= b + 0.05)
            where = f"{r['group']} {r['label'] or ''}".strip() if r['group'] else r['kind']
            errors.append(f'SAID ONCE: {where} {fmt_ts(a)}-{fmt_ts(b)} removes words not said again nearby '
                          f'(only {share:.0%} found again): "{text[:160]}". Keep them, or add '
                          '"said_once_ok": "<why>" to the decision if they are truly not for the viewer.')
        if k in edges and share >= SAID_ONCE_COVER:
            p, q, side = edges[k]
            where = f"{r['group']} {r['label'] or ''}".strip() if r['group'] else r['kind']
            errors.append(f'SAID ONCE ({side}): {where} {fmt_ts(a)}-{fmt_ts(b)} removes "{words[p]["w"]} {words[q]["w"]}" '
                          f'(at {fmt_ts(words[p]["s"])}), words nothing kept within {EDGE_NEAR_S:.0f} s says, though the '
                          f'rest of it is said again. Keep them (move the removal\'s {side} past them), or add '
                          f'"edge_ok": "<why>" to the decision if they are not for the viewer.')
        if b - a > LONG_REMOVAL_S and not r.get('game'):
            warns.append(f"a long removal: {fmt_ts(a)}-{fmt_ts(b)} ({b - a:.0f} s, {r['group'] or r['kind']}): check it")
    spans = sorted((r['range'][0], r['range'][1], r['group'] or r['kind']) for r in active if not r.get('keep_only'))
    for (a, b, x), (c, d, y) in zip(spans, spans[1:]):
        if c < b - 0.05 and x != y:
            warns.append(f'removals of {x} and {y} overlap at {fmt_ts(c)} (they are joined)')
    return removals, errors, warns


# ---------------------------------------------------------------- building

def build(pdir, project, words, takes, cut, cfg, removals):
    total = project['duration']
    sources = project['sources']
    tl_fps = rate(project['fps'])
    from . import gamecam, gamecut
    game = gamecam.game(project, cfg) if takes.get('game') else None     # EK-028: silence is judged with the game
    if game:
        cfg = gamecut.settings_for(cfg)
    from .voiceonly import settings_for                  # EK-032: only his voice: a story teller's pauses stay
    cfg = settings_for(project, cfg)
    pad_out, pad_in = tl.pads(cfg)
    restored = cut.get('restored') or []
    for r in removals:
        r['restored'] = is_restored(r, restored)
    real = [r for r in removals if not r.get('keep_only')]
    active = [r for r in real if not r['restored']]
    keep_p = [tuple(x['range']) for x in cut.get('keep_pauses') or []]
    keep_p += [(s['offset'], round(s['offset'] + s['duration'], 6)) for s in sources if s.get('keep')]      # (EK-036: a stretch without words he keeps)
    from .actions import kept as kept_actions
    acts = kept_actions(takes, cut, cfg)             # 2.1.0: actions with no words stay (settings "keep_action")
    short = [r['range'] for r in active if r['kind'] == SHORTER]
    if short:                                        # EK-027: a pause or an action kept for a line goes with that line
        from .shorten import still_held
        keep_p, acts = still_held(words, short, keep_p), still_held(words, short, acts)
    sounds = load_json(pdir / 'sounds.json', {}) or {}
    protect = [(e[0], e[1]) for e in sounds.get('laughter', [])]
    max_pause = float(cfg.get('max_pause', 0.6))
    gone = tl.removed_mask(words, [r['range'] for r in active])
    # 1.1.0: a lone "to" / "so" / "aur" left between a removed take and a long pause goes with the take (numbered, so
    # `keep` brings it back)
    for s, e, wd in tl.lone_words(words, gone, keep_p + protect):
        r = {'range': [round(s - 0.02, 3), round(e + 0.02, 3)], 'kind': 'lone word', 'group': None, 'label': wd,
             'reason': f'"{wd}" was left alone between a removed take and a long pause: it goes with the take',
             'sure': True}
        r['restored'] = is_restored(r, restored)
        real.append(r)
        if not r['restored']:
            active.append(r)
    gone = tl.removed_mask(words, [r['range'] for r in active])
    if game:                                         # (silence next to a removal can be a car on fire: it stays as judged)
        for r in active:
            r['exact'] = bool(r.get('game')) or r['kind'] == 'extra'
    regions = tl.removal_regions(words, active, total, pad_out, pad_in, keep_p + acts, max_pause, protect)
    # the dead air at both ends: numbered removals too, so `keep` can bring them back
    for a, b, which in [] if game else tl.head_tail(words, gone, total, acts):
        r = {'range': [a, b], 'kind': 'dead air', 'group': None, 'label': which,
             'reason': 'silence before the first word' if which == 'head' else 'silence after the last word',
             'sure': True}
        r['restored'] = is_restored(r, restored)
        real.append(r)
        if not r['restored']:
            active.append(r)
            regions.append([a, b, len(active) - 1])
    pauses = gamecut.pauses(takes, protect + keep_p) if game else tl.pause_cuts(words, gone, regions, cfg, protect, keep_p, acts)
    final = tl.drop_slivers(tl.merge_cuts([[a, b, 'removal'] for a, b, _ in regions]) + pauses, total)
    pauses = [c for c in final if c[2] in ('pause', 'filler')]
    cuts = tl.merge_cuts(final)
    stretches = tl.kept_stretches(cuts, total)
    pieces = tl.snap_pieces(stretches, sources, words)
    n_frames = tl.rec_map(pieces, tl_fps, sources)
    fades = tl.piece_fades(pieces, words)
    if game:
        fades = gamecut.soft(pieces, fades, words)

    # numbers: every removal (also restored ones) in time order, so the numbers stay put after a `keep`
    real.sort(key=lambda r: r['range'][0])
    starts = [w['s'] for w in words]
    for n, r in enumerate(real, 1):
        r['num'] = n
        a, b = r['range']
        lo, hi = tl.word_range(words, a, b, starts)
        r['text'] = ' '.join(words[i]['w'] for i in range(lo, hi) if gone[i] and tl.overlap(words[i]['s'], words[i]['e'], a, b) > 0)
        reg = [x for x in regions if x[2] is not None and active[x[2]] is r] if not r['restored'] else []
        r['cut'] = [min(x[0] for x in reg), max(x[1] for x in reg)] if reg else None
        r['clean_at'] = round(tl.clean_time(pieces, (r['cut'] or r['range'])[0], tl_fps), 2)

    media = {}
    for k, s in enumerate(sources):
        # 'duration': the whole file's (a part moved with `move` is a stretch of its file; src_in/src_out are file times)
        media[f'm{k + 1}'] = {'path': s['path'], 'edit_copy': None, 'duration': s.get('file_duration', s['duration']),
                              'fps': s['fps'], 'kind': 'raw', 'part': k, 'vfr': s.get('vfr', False), 'width': s['width'],
                              'height': s['height'], 'audio_tracks': s.get('audio_tracks', 1)}
        if sum(1 for x in sources if x['path'] == s['path']) > 1:
            media[f'm{k + 1}']['shared_file'] = True            # one file in several parts (moved lines)
    old = load_json(pdir / 'timeline.json', {}) or {}
    for mid, m in (old.get('media') or {}).items():           # edit copies made earlier stay known
        if mid in media and m.get('path') == media[mid]['path'] and m.get('edit_copy') \
                and bool(m.get('shared_file')) == bool(media[mid].get('shared_file')):
            media[mid]['edit_copy'] = m['edit_copy']
            media[mid]['edit_copy_map'] = m.get('edit_copy_map')
    v1, a1 = [], []
    for p, (f_in, f_out) in zip(pieces, fades):
        mid = f"m{p['part'] + 1}"
        lo, hi = tl.word_range(words, p['a'], p['b'], starts)
        inside = [w for w in words[lo:hi] if w['e'] > p['a'] and w['s'] < p['b']]
        note = (inside[0]['w'] + ' ... ' + inside[-1]['w']) if len(inside) > 1 else (inside[0]['w'] if inside else '')
        base = {'media': mid, 'src_in': p['src_in'], 'src_out': p['src_out'], 'rec_in': p['rec_in'],
                'in_f': p['f_in'], 'out_f': p['f_out'], 'rec_f': p['rec_f'], 'len_f': p['len_f'],
                'rec_range': [p['a'], p['b']]}
        v1.append({**base, 'note': note[:80]})
        a1.append({**base, 'fade_in': f_in, 'fade_out': f_out})

    markers, used = [], set()

    def add_marker(t, color, name, note, kind, num=None):
        f = int(round(Fraction(t).limit_denominator(100000) * tl_fps))
        f = min(max(0, f), max(0, n_frames - 1))
        while f in used:                                   # Resolve keeps one marker per frame
            f += 1
        used.add(f)
        markers.append({'at': round(float(Fraction(f) / tl_fps), 4), 'frame': f, 'color': color, 'name': name,
                        'note': note, 'kind': kind, 'num': num})

    for r in real:
        if r['restored']:
            continue
        unsure = not r.get('sure', True)
        what = r['group'] or r['kind']
        add_marker(r['clean_at'], COLORS['unsure'] if unsure else COLORS['removal'],
                   f"{'check' if unsure else 'cut'} #{r['num']}",
                   f"{'UNSURE, please check. ' if unsure else ''}removed ({what}): \"{r['text'][:120]}\""
                   + (f" - {r['reason']}" if r.get('reason') else ''), 'removal', r['num'])
    for r in removals:
        if r.get('keep_only'):
            at = tl.clean_time(pieces, r['range'][0], tl_fps)
            add_marker(at, COLORS['unsure'], f"check {r['group']}",
                       f"UNSURE, kept: {r['group']} - {r.get('reason', '')}", 'unsure-kept')
    markers.sort(key=lambda m: m['frame'])

    removed = []
    for r in real:
        if r['restored'] or not r['cut']:
            continue
        for p in tl.snap_pieces([r['cut']], sources, []):
            removed.append({'num': r['num'], 'media': f"m{p['part'] + 1}", 'src_in': p['src_in'], 'src_out': p['src_out'],
                            'in_f': p['f_in'], 'out_f': p['f_out'], 'name': f"#{r['num']} {r['group'] or r['kind']}",
                            'note': r['text'][:200]})

    pause_n = sum(1 for c in pauses if c[2] == 'pause')
    saved_pause = sum(c[1] - c[0] for c in pauses)
    cold_open = None
    op = cut.get('opening') or {}


    def tail_of(rng):
        # a bit of the recording played in the opening only, even if the video has it cut
        out = []
        for p in tl.snap_pieces([[float(rng[0]), float(rng[1])]], sources, []) if rng else []:
            fr = tl.grid_of(sources[p['part']])
            n = int(round(Fraction(p['f_out'] - p['f_in']) / fr * tl_fps))
            if n > 0:
                out.append({'media': f"m{p['part'] + 1}", 'src_in': p['src_in'], 'src_out': p['src_out'],
                            'len_f': n, 'range': [round(p['a'], 3), round(p['b'], 3)]})
        return out

    def event(part, ra, rb):
        fa, fb = (int(round(Fraction(tl.clean_time(pieces, t, tl_fps)).limit_denominator(100000) * tl_fps)) for t in (ra, rb))
        fa, fb = tl.cold_open_edges(fa, min(n_frames, fb), fa + int(tl_fps * 2 / 5), fb - int(tl_fps * 2 / 5), [it['rec_f'] for it in v1[1:]])
        if fb - fa < int(tl_fps):
            return None
        said = ' '.join(w['w'] for i, w in enumerate(words) if not gone[i] and w['s'] >= ra - 0.05 and w['e'] <= rb + 0.05)
        return {'f0': fa, 'f1': fb, 'len_f': fb - fa, 't0': round(float(Fraction(fa) / tl_fps), 4), 't1': round(float(Fraction(fb) / tl_fps), 4),
                'lines': [part.get('from') or 'L1', part.get('to') or part.get('from') or 'L1'], 'say': said[:200], 'seen': str(part['seen'])[:200],
                **{k: part[k] for k in ('words', 'words_at') if part.get(k) is not None}}

    def hook(part):
        # a strong later line played first (a teaser); it stays in its place too. Kept out of the tracks: only the
        # preview and the Resolve files put it in front (timeline.with_cold_open), so every clean time stays as it is
        ra, rb = float(part['range'][0]), float(part['range'][1])
        if part.get('seen') and project.get('stream'):      # EK-052: it is there for what is seen: with or without words, to the frame
            return event(part, ra, rb)
        idx = [i for i, w in enumerate(words) if w['s'] >= ra - 0.01 and w['e'] <= rb + 0.01]
        inside = [words[i] for i in idx if not gone[i]]    # a retake cut out inside it stays out
        if idx and not gone[idx[0]] and not gone[idx[-1]]:
            n_end = n_frames
            fa = int(round(Fraction(max(0.0, tl.clean_time(pieces, ra, tl_fps) - 0.08)).limit_denominator(100000) * tl_fps))
            fb = int(round(Fraction(tl.clean_time(pieces, rb, tl_fps) + 0.25).limit_denominator(100000) * tl_fps))
            fa, fb = max(0, fa), min(n_end, fb)
            # 1.1.1 (the owner's review): its padding never runs over a cut into the next take (a quarter second of
            # another shot, zoomed, flashed at its end) or starts with the end of the take before
            cuts = [it['rec_f'] for it in v1[1:]]
            if inside:
                first_f = int(round(Fraction(tl.clean_time(pieces, inside[0]['s'], tl_fps)).limit_denominator(100000) * tl_fps))
                last_f = int(round(Fraction(tl.clean_time(pieces, inside[-1]['e'], tl_fps)).limit_denominator(100000) * tl_fps))
                fa, fb = tl.cold_open_edges(fa, fb, first_f, last_f, cuts)
            if fb - fa >= int(tl_fps):
                got = {'f0': fa, 'f1': fb, 'len_f': fb - fa, 't0': round(float(Fraction(fa) / tl_fps), 4),
                       't1': round(float(Fraction(fb) / tl_fps), 4), 'lines': [part.get('from'), part.get('to')],
                       'say': ' '.join(w['w'] for w in inside)[:200], **({k: part[k] for k in ('words', 'words_at') if part.get(k) is not None} if project.get('stream') else {})}
                tail = tail_of(part.get('tail')) if op.get('parts') else []      # words cut from the video since, still
                if tail:                                                          # in the opening (the hook as it was)
                    ta, tb = float(part['tail'][0]), float(part['tail'][1])
                    got['tail'] = tail
                    got['say'] = (got['say'] + ' ' + ' '.join(w['w'] for w in words if w['s'] >= ta - 0.01
                                                              and w['e'] <= tb + 0.01)).strip()[:300]
                return got
        return None
    if op.get('kind') == 'cold_open' and (op.get('parts') or op.get('range')):
        hooks = []
        for part in op.get('parts') or [op]:
            h = hook(part)
            if h:
                hooks.append(h)
            elif op.get('parts'):
                print(f"   ! the opening's \"{part['seen']}\" is cut out of the video (or is under a second): left out of the opening" if part.get('seen') and project.get('stream') else
                      f"   ! the opening's line {part.get('from')}-{part.get('to')} has words that were cut out (or is "
                      'under a second): left out of the opening', flush=True)
        if hooks:
            cold_open = tl.cold_open_of(hooks)
            brk = tl.cold_open_break(tl_fps)            # 1.1.1: the TV break before the video's real start
            if brk:
                cold_open['break'] = brk
            tail = tail_of(op.get('tail'))              # 1.1.4 (the owner: "keep the fumble for the first hook"): a
            if tail:                                    # bit of the recording played at its end only
                cold_open['tail'] = (cold_open.get('tail') or []) + tail
            from .teaser import look_for, look_of       # the teaser look: black and white, "COMING UP" (EK-019: by
            look = look_for(pdir, op, float(Fraction(n_frames) / tl_fps), old.get('cold_open'))      # itself in a long video)
            if look:
                cold_open['look'] = look
            if op.get('look') is None and look_of({'cold_open': cold_open}):
                print(f'   the opening looks like a teaser: black and white, "{look["label"]}" at the top (a video over '
                      f'{settings().get("teaser_min_s", 600):.0f} s; cut.json, opening "look": {{"style": "none"}} = plain)')
    timeline = {
        'version': TIMELINE_V, 'fps': rate_str(tl_fps), 'width': project['width'], 'height': project['height'],
        'sample_rate': SAMPLE_RATE, 'media': media,
        'tracks': {'V1': v1, 'V2': [], 'V3': [], 'A1': a1, 'A2': [], 'A3': []},
        'markers': markers, 'removed': removed,
        'frames': n_frames, 'duration': round(float(Fraction(n_frames) / tl_fps), 4),
        'built': datetime.now().isoformat(timespec='seconds'),
        'stats': {'raw': total, 'clean': round(float(Fraction(n_frames) / tl_fps), 2), 'pieces': len(pieces),
                  'pauses': pause_n, 'pause_saved': round(saved_pause, 1),
                  'fillers': sum(1 for c in pauses if c[2] == 'filler')},
    }
    if game:
        timeline['gaming'] = {'webcam': game['cam']}     # (no zoom by itself, no blur, his face only in the webcam)
    if project.get('voice_only'):                        # EK-032: only his voice: no zoom, no face, a picture for every second
        timeline['voice_only'] = True
    from . import alongside                             # EK-029: the second recording, in time with every piece
    alongside.lay(pdir, project, timeline, quiet=False)
    if cold_open:
        timeline['cold_open'] = cold_open
        if cold_open.get('look'):                       # (polish draws it again with the logo and your colours)
            from .teaser import lay_label
            lay_label(pdir, timeline)
        if project.get('stream'):
            from .hearagain import lines as heard_twice
            from .teaser import lay_words, words_lines  # EK-052: his words over it, where a viewer would not catch them
            for ln in words_lines(lay_words(pdir, timeline)) + heard_twice(pdir, timeline):
                print(f'   {ln}', flush=True)
    elif op.get('kind') == 'cold_open':
        print(f"   ! the cold open ({op.get('from')}-{op.get('to')}) has words that were cut out: left out", flush=True)
    return timeline, real


def merge_parts(pdir):
    """takes-parts/part-NN.json (one per helper agent) -> cut.json."""
    files = sorted((pdir / 'takes-parts').glob('part-*.json'))
    if not files:
        die('no takes-parts/part-NN.json to merge')
    out = {'decisions': [], 'extra_removals': [], 'keep_pauses': [], 'notes': ''}
    for f in files:
        d = load_json(f, {}) or {}
        out['decisions'] += d.get('decisions') or []
        out['extra_removals'] += d.get('extra_removals') or []
        out['keep_pauses'] += d.get('keep_pauses') or []
        if d.get('notes'):
            out['notes'] += f"[{f.stem}] {d['notes']}\n"
    old = load_json(pdir / 'cut.json')
    if old:
        out['restored'] = old.get('restored') or []
        out['manual_removals'] = old.get('manual_removals') or []
        out['decisions'] += [d for d in old.get('decisions') or [] if str(d.get('group')).startswith('M')]   # no helper has these
        shutil.copy2(pdir / 'cut.json', pdir / 'cut.before-merge.json')
    save_json(pdir / 'cut.json', out)
    print(f'-> joined {len(files)} part(s) into cut.json: {len(out["decisions"])} decision(s)')


def load_all(pdir):
    from .quickwords import refuse
    refuse(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    words = load_json(pdir / 'transcript' / 'words.json')
    takes = load_json(pdir / 'takes.json')
    if not words:
        die(f'no transcript in {pdir.name}: run transcribe first')
    if not takes:
        die(f'no takes.json in {pdir.name}: run `python run.py takes {pdir.name}` first')
    return project, words, takes


def run(pdir, only_check=False):
    """Check cut.json and (unless only_check) build timeline.json and review.md."""
    project, words, takes = load_all(pdir)
    cfg = settings()
    cut, errors = load_cut(pdir)
    if cut is None:
        for e in errors:
            print(f'   PROBLEM  {e}')
        sys.exit(1)
    removals, errors, warns = check(pdir, project, words, takes, cut, cfg)
    n_dec = len(cut.get('decisions') or [])
    print(f"-> cut.json: {n_dec} decision(s) for {len(takes.get('groups', []))} group(s), "
          f"{len([r for r in removals if not r.get('keep_only')])} removal(s)")
    for w in warns:
        print(f'   warning  {w}')
    for e in errors:
        print(f'   PROBLEM  {e}')
    if errors:
        print(f'-> {len(errors)} problem(s): fix cut.json, then run  python run.py cut {pdir.name} --check  again')
        sys.exit(1)
    if only_check:
        print('-> cut.json is fine. next: python run.py cut ' + pdir.name)
        return
    timeline, numbered = build(pdir, project, words, takes, cut, cfg, removals)
    if cfg.get('level_voice', True) and not timeline.get('gaming'):     # 1.1.0: one take much louder than the next: evened out
        from .finalcheck import level_voice
        try:
            level_voice(pdir, timeline, numbered)
        except (OSError, ValueError, KeyError) as e:
            print(f'   ! the voice levels could not be measured ({e}): left as recorded', flush=True)
    save_json(pdir / 'timeline.json', timeline)
    if project.get('shortened'):                        # EK-027: the full version stays, next to the short one
        from .shorten import keep_full
        keep_full(pdir, project, words, takes, cut, cfg)
    save_json(pdir / 'removals.json', [{k: r.get(k) for k in ('num', 'range', 'cut', 'kind', 'group', 'label', 'text',
                                                              'reason', 'sure', 'restored', 'clean_at', 'said_again')}
                                       for r in numbered])
    from . import review
    path = review.write(pdir, project, words, takes, cut, timeline, numbered)
    s = timeline['stats']
    gone = s['raw'] - s['clean']
    print(f"-> clean timeline: {fmt_ts(s['raw'])} -> {fmt_ts(s['clean'])} ({gone / max(1e-6, s['raw']):.0%} removed), "
          f"{s['pieces']} pieces, {len(timeline['markers'])} marker(s)")
    print(f"-> {pdir / 'timeline.json'}\n-> {path}")
    for ln in left_alone(pdir, numbered):
        print(ln)
    if project.get('target_minutes') or project.get('shortened'):
        from .shorten import after_cut                  # EK-027: he asked for a length
        for ln in after_cut(pdir, project, timeline):
            print(ln)
    if project.get('stream'):
        from .opening import after_cut as opens           # EK-052: is something seen in every part of a stream's opening?
        for ln in opens(pdir, project):
            print(ln, flush=True)
        from .scenestart import lines as begins_after     # 1 January 2027: a scene that begins after what it is about
        for ln in begins_after(pdir, project):
            print(ln)
        from .saidagain import for_cut as said_again      # ... and live talk that turns one thing over and over
        for ln in said_again(pdir, project, timeline, words, load_json(pdir / 'transcript' / 'sentences.json') or [], cut):
            print(ln)
        from .stream import after_cut as as_long         # EK-030: a video made from a whole stream
        for ln in as_long(project, timeline):
            print(ln)
    print(f'next: python run.py render {pdir.name}   and   python run.py export {pdir.name}')


def left_alone(pdir, removals):
    """A line for the words nobody took out: they stood alone after a removal and went with it, and only review.md said so (31 Dec 2026: an "Ok." a piece
    of music should have ended on)."""
    rows = [r for r in removals if r['kind'] == 'lone word' and not r.get('restored')]
    if not rows:
        return []
    return [f'   went with what was cut beside them (a single short word, nothing else around it): ' + ', '.join(f"#{r['num']} {fmt_ts(r['range'][0])} \"{r['label']}\"" for r in rows[:8])
            + (f' and {len(rows) - 8} more' if len(rows) > 8 else '') + f'. One back: python run.py keep {pdir.name} {rows[0]["num"]}']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='only check cut.json, build nothing')
    ap.add_argument('--merge', action='store_true', help="join the helper agents' takes-parts/part-NN.json first")
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.merge:
        merge_parts(pdir)
    run(pdir, a.check)


if __name__ == '__main__':
    main()
