"""The clean timeline: which stretches of the recording stay, snapped to whole words and to frames.

Shared by `takes` (to count the pauses), `cut` (to build timeline.json), `render`, `export` and `qa`.

Times. Words and decisions use RECORDING time: seconds from the start of the first file, as if all
parts were one file. A piece of the timeline uses SOURCE time: seconds inside its own file. Every
edge is snapped to that file's frame grid (a whole number of frames), so picture and sound of a piece
start and end on the same frame and DaVinci Resolve keeps them linked and in sync.

The pause rules come from ClipKaro's clipper/cut.py (`jump_pieces`, `snap_range`, `join_fade`,
`piece_fades`; same owner, MIT), with EditKaro's values for long videos (slightly more air).
"""
import bisect
from fractions import Fraction

from .common import FILLERS, norm_token, rate

# ---- every threshold of the clean cut, in one place ----
PAD_IN_SHARE = 0.6     # air kept before the next word = this share of "pad" (0.15 s for pad 0.25): a breath
                       # in is shorter than the tail of a word dying away, so less is kept before a word
EDGE_GAP = 0.02        # a cut edge stays at least this far from a kept word
MIN_SAVE = 0.30        # a pause is shortened only when that saves at least this much: a jump of the picture
                       # for less than a third of a second looks like a glitch, not an edit
MIN_PIECE = 0.70       # shortening pauses never leaves a piece shorter than this (it would flicker)
MIN_FILLER_CUT = 0.15  # an "um" is cut out only when that removes at least this much
LEAD = 0.30            # the clean video starts this long before the first kept word ...
TAIL = 0.60            # ... and ends this long after the last one
INSIDE = 0.12          # an edge this far inside a kept word counts as cutting it (Whisper's word times are
                       # +-0.1 s, so less than this is no evidence of a cut word)


def pads(cfg):
    pad = float(cfg.get('pad', 0.25))
    return pad, round(pad * PAD_IN_SHARE, 3)


def is_filler(w):
    return norm_token(w['w']) in FILLERS


def overlap(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


MAX_WORD = 5.0         # no word lasts longer (a guard for the fast word lookup below)


def word_range(words, a, b, starts=None):
    """(first, last + 1) indexes of the words that touch [a, b]: a fast lookup for long recordings.
    starts: [w['s'] for w in words] (made once and passed in when called many times)."""
    starts = starts if starts is not None else [w['s'] for w in words]
    i = bisect.bisect_left(starts, a - MAX_WORD)
    j = bisect.bisect_right(starts, b)
    while i < j and words[i]['e'] <= a:
        i += 1
    return i, j


# ---------------------------------------------------------------- removals -> regions to cut

def removed_mask(words, ranges):
    """[bool per word]: True when at least half of the word lies inside one of the ranges."""
    out = [False] * len(words)
    starts = [w['s'] for w in words]
    for a, b in ranges:
        lo, hi = word_range(words, a, b, starts)
        for i in range(lo, hi):
            w = words[i]
            if overlap(w['s'], w['e'], a, b) >= 0.5 * max(1e-3, w['e'] - w['s']):
                out[i] = True
    return out


def _between(lo, hi, want):
    """want, kept inside [lo, hi]; the middle when the room is too small."""
    if lo > hi:
        return (lo + hi) / 2
    return min(hi, max(lo, want))


def removal_regions(words, removals, total, pad_out, pad_in):
    """The stretches of the recording a set of removals takes out, snapped to whole words.
    removals: [{"range": [a, b], ...}] in recording seconds. -> [[a, b, removal index], ...] sorted.

    The words decide, not the exact numbers: a word at least half inside a removal goes, the others
    stay whole. Each edge then sits in the quiet between a kept word and a removed one, keeping
    pad_out of air after the kept word before, and pad_in before the kept word after. A removal with
    no word inside (a cough, dead air) is cut as given, but never into a kept word."""
    gone = removed_mask(words, [r['range'] for r in removals])
    starts = [w['s'] for w in words]
    out = []
    for k, r in enumerate(removals):
        a, b = r['range']
        lo, hi = word_range(words, a, b, starts)
        inside = [i for i in range(lo, hi) if gone[i] and
                  overlap(words[i]['s'], words[i]['e'], a, b) >= 0.5 * max(1e-3, words[i]['e'] - words[i]['s'])]
        if inside:
            i0, i1 = inside[0], inside[-1]
            lo_w, hi_w = words[i0]['s'], words[i1]['e']
            prev = next((words[j] for j in range(i0 - 1, -1, -1) if not gone[j]), None)
            nxt = next((words[j] for j in range(i1 + 1, len(words)) if not gone[j]), None)
            # each edge sits in the quiet between a kept word and a removed one: pad_out of air stays
            # after the kept word before, pad_in before the kept word after (less when the quiet is short)
            if prev:
                start = _between(prev['e'] + EDGE_GAP, lo_w - EDGE_GAP, prev['e'] + pad_out)
            else:
                start = max(0.0, min(a, lo_w - EDGE_GAP))
            if nxt:
                end = _between(hi_w + EDGE_GAP, nxt['s'] - EDGE_GAP, nxt['s'] - pad_in)
            else:
                end = min(total, max(b, hi_w + EDGE_GAP))
        else:
            # no word inside (a cough, dead air): the range as given, moved off any word it touches
            start, end = a, b
            lo, hi = word_range(words, a - 1, b + 1, starts)
            for w in words[lo:hi]:
                if w['s'] - INSIDE < start < w['e']:
                    start = w['e'] + EDGE_GAP
                if w['s'] < end < w['e'] + INSIDE:
                    end = w['s'] - EDGE_GAP
        start, end = max(0.0, start), min(total, end)
        if end - start > 0.04:
            out.append([round(start, 3), round(end, 3), k])
    out.sort()
    return out


def head_tail(words, gone, total):
    """Dead air before the first kept word and after the last: [[a, b, 'head'|'tail'], ...]."""
    kept = [w for w, g in zip(words, gone) if not g]
    if not kept:
        return []
    out = []
    if kept[0]['s'] - LEAD > 0.15:
        out.append([0.0, round(kept[0]['s'] - LEAD, 3), 'head'])
    if total - (kept[-1]['e'] + TAIL) > 0.15:
        out.append([round(kept[-1]['e'] + TAIL, 3), round(total, 3), 'tail'])
    return out


# ---------------------------------------------------------------- pauses

def pause_cuts(words, gone, regions, cfg, protect=(), keep=()):
    """Long pauses (and "um"/"uh" sounds) between kept words, shortened: [[a, b, 'pause'|'filler'], ...].
    protect: [(a, b)] stretches never cut into (laughter); keep: [(a, b)] pauses Claude keeps on purpose."""
    pad_out, pad_in = pads(cfg)
    max_pause = float(cfg.get('max_pause', 0.6))
    cut_fillers = bool(cfg.get('cut_fillers', True))
    blocked = sorted((a, b) for a, b, *_ in regions)
    block_starts = [a for a, _ in blocked]
    kept = [i for i, g in enumerate(gone) if not g]
    core = [i for i in kept if not is_filler(words[i])]
    out = []
    for i, j in zip(core, core[1:]):
        a, b = words[i], words[j]
        k = bisect.bisect_left(block_starts, b['s'])
        if any(x < b['s'] and a['e'] < y for x, y in blocked[max(0, k - 3):k + 1]):
            continue                                   # a removal is between them: it decides the join
        between = [k for k in range(i + 1, j) if not gone[k]]
        fill = [words[k] for k in between if is_filler(words[k])] if cut_fillers else []
        others = [words[k] for k in between if not is_filler(words[k])]
        if others:
            continue
        gap = b['s'] - a['e']
        if fill:
            c0 = _between(a['e'] + EDGE_GAP, fill[0]['s'] - EDGE_GAP, a['e'] + pad_out)
            c1 = _between(fill[-1]['e'] + EDGE_GAP, b['s'] - EDGE_GAP, b['s'] - pad_in)
            kind, least = 'filler', MIN_FILLER_CUT
        elif gap > max_pause:
            c0, c1, kind, least = a['e'] + pad_out, b['s'] - pad_in, 'pause', MIN_SAVE
        else:
            continue
        if c1 - c0 < least:
            continue
        if any(x < c1 and c0 < y for x, y in list(protect) + list(keep)):
            continue
        out.append([round(c0, 3), round(c1, 3), kind])
    return out


def drop_slivers(cuts, total):
    """Pause cuts that would leave a piece shorter than MIN_PIECE are given up (the pause stays).
    Removals are never given up. cuts: [[a, b, kind], ...] sorted, not overlapping."""
    cuts = sorted(cuts)
    changed = True
    while changed:
        changed = False
        edges = [0.0] + [x for c in cuts for x in (c[0], c[1])] + [total]
        for k in range(len(cuts) + 1):
            a, b = edges[2 * k], edges[2 * k + 1]
            if b - a >= MIN_PIECE:
                continue
            near = [c for c in (cuts[k - 1] if k > 0 else None, cuts[k] if k < len(cuts) else None)
                    if c and c[2] in ('pause', 'filler')]
            if near:
                cuts.remove(min(near, key=lambda c: c[1] - c[0]))
                changed = True
                break
    return cuts


def merge_cuts(cuts):
    """Overlapping or touching cuts joined (the first one's kind wins). [[a, b, kind], ...]"""
    out = []
    for c in sorted(cuts):
        if out and c[0] <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], c[1])
        else:
            out.append(list(c))
    return out


def kept_stretches(cuts, total):
    """The complement of the cuts: [[a, b], ...] in recording time."""
    out, t = [], 0.0
    for a, b, *_ in sorted(cuts):
        if a > t + 1e-6:
            out.append([t, a])
        t = max(t, b)
    if total > t + 1e-6:
        out.append([t, total])
    return out


# ---------------------------------------------------------------- parts and frames

def part_of(sources, t):
    k = 0
    for i, s in enumerate(sources):
        if t >= s['offset'] - 1e-6:
            k = i
    return k


def split_at_parts(stretches, sources):
    """[[a, b, part], ...]: a stretch over the join of two files becomes two."""
    out = []
    for a, b in stretches:
        while True:
            k = part_of(sources, a)
            end = sources[k]['offset'] + sources[k]['duration']
            if k + 1 < len(sources) and b > end + 1e-6:
                if end - a > 1e-3:
                    out.append([a, end, k])
                a = end
            else:
                out.append([a, b, k])
                break
    return out


def to_frame(t, fps):
    return int(round(Fraction(t).limit_denominator(100000) * fps))


def snap_pieces(stretches, sources, words):
    """Recording-time stretches -> pieces on each file's frame grid:
    [{"part", "f_in", "f_out", "src_in", "src_out", "a", "b"}] (f_* in that file's frames). An edge that
    rounding would push into a kept word moves out by one frame instead."""
    out = []
    starts = [w['s'] for w in words]
    for a, b, k in split_at_parts(stretches, sources):
        src = sources[k]
        fps = rate(src['fps'])
        off = src['offset']
        last = to_frame(src['duration'], fps)
        f_in, f_out = to_frame(a - off, fps), min(last, to_frame(b - off, fps))
        near = [words[i] for x in (a, b) for i in range(*word_range(words, x - 0.5, x + 0.5, starts))]
        for w in near:
            if w.get('part', k) != k:
                continue
            ws, we = w['s'] - off, w['e'] - off
            t_in = float(f_in / fps)
            if ws + INSIDE < t_in < we and ws < a - off + 1e-3:
                f_in = max(0, f_in - 1)                      # rounded into the word it starts before
            t_out = float(f_out / fps)
            if ws < t_out < we - INSIDE and we > b - off - 1e-3:
                f_out = min(last, f_out + 1)
        if f_out <= f_in:
            continue
        out.append({'part': k, 'f_in': f_in, 'f_out': f_out,
                    'src_in': round(float(f_in / fps), 6), 'src_out': round(float(f_out / fps), 6),
                    'a': round(off + float(f_in / fps), 6), 'b': round(off + float(f_out / fps), 6)})
    return out


def join_fade(gap):
    """(fade in, fade out) seconds at a join that skips `gap` seconds of the recording. Dialogue editors
    use a few ms at a plain cut and 20-100 ms where the room sound changes (more is heard).
    (From ClipKaro's cut.join_fade; its 20 s "jump" level is kept.)"""
    if abs(gap) > 20.0:
        return 0.06, 0.08
    if abs(gap) > 2.0:
        return 0.03, 0.05
    return 0.01, 0.03


def piece_fades(pieces, words):
    """(fade_in, fade_out) per piece: click-free joins, each fade kept inside the quiet before the first
    word / after the last word of the piece, so a fade never touches speech (ClipKaro's piece_fades)."""
    out = []
    starts = [w['s'] for w in words]
    for k, p in enumerate(pieces):
        lo, hi = word_range(words, p['a'], p['b'], starts)
        inside = [w for w in words[lo:hi] if w['e'] > p['a'] and w['s'] < p['b']]
        first_s = inside[0]['s'] if inside else p['b']
        last_e = inside[-1]['e'] if inside else p['a']
        f_in, f_out = 0.01, 0.03
        if k > 0:
            f_in = join_fade(p['a'] - pieces[k - 1]['b'])[0]
        if k + 1 < len(pieces):
            f_out = join_fade(pieces[k + 1]['a'] - p['b'])[1]
        else:
            f_out = 0.12                                   # the very end: a soft tail
        f_in = max(0.005, min(f_in, first_s - p['a'] - 0.005))
        f_out = max(0.005, min(f_out, p['b'] - last_e - 0.005))
        out.append((round(f_in, 3), round(f_out, 3)))
    return out


def rec_map(pieces, tl_fps, sources):
    """Adds rec_f (timeline frame where the piece starts), len_f and rec_in (seconds) to each piece.
    A piece from a file with another frame rate is counted in timeline frames."""
    t = 0
    for p in pieces:
        fps = rate(sources[p['part']]['fps'])
        n = p['f_out'] - p['f_in']
        if fps != tl_fps:
            n = int(round(Fraction(n) / fps * tl_fps))
        p['rec_f'], p['len_f'] = t, n
        p['rec_in'] = round(float(Fraction(t) / tl_fps), 6)
        t += n
    return t


def clean_time(pieces, t, tl_fps):
    """Recording time t -> seconds in the clean video (a removed moment maps to the join after it)."""
    for p in pieces:
        if t < p['a']:
            return float(Fraction(p['rec_f']) / tl_fps)
        if t <= p['b']:
            return float(Fraction(p['rec_f']) / tl_fps) + min(t - p['a'], float(Fraction(p['len_f']) / tl_fps))
    if pieces:
        last = pieces[-1]
        return float(Fraction(last['rec_f'] + last['len_f']) / tl_fps)
    return 0.0


# ---------------------------------------------------------------- the cold open (0.7.0)

IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.webp')


def with_cold_open(timeline):
    """A copy of the timeline with the cold open (timeline['cold_open']: a stretch of the clean video, f0-f1) played
    first: every track's items in that stretch, trimmed and moved to the start, then everything as it was, later by
    the cold open's length. timeline.json itself never holds it (every clean time stays valid); the Resolve files use
    this copy. Without a cold open: the timeline itself."""
    import copy
    co = timeline.get('cold_open')
    if not co:
        return timeline
    fps = rate(timeline['fps'])
    f0, f1 = int(co['f0']), int(co['f1'])
    n = f1 - f0

    def sec(f):
        return float(Fraction(f) / fps)

    def is_still(it):
        m = timeline['media'].get(it.get('media'), {})
        return m.get('kind') == 'still' or str(m.get('path', '')).lower().endswith(IMAGE_EXT)

    out = copy.deepcopy(timeline)
    for name, items in timeline['tracks'].items():
        front, rest = [], []
        for it in items:
            a, b = it['rec_f'], it['rec_f'] + it['len_f']
            x, y = max(a, f0), min(b, f1)
            if y > x:
                new = copy.deepcopy(it)
                new.update(rec_f=x - f0, len_f=y - x, rec_in=round(sec(x - f0), 6), cold_open=True)
                if is_still(it):
                    new['src_in'], new['src_out'] = 0.0, round(sec(y - x), 6)
                elif 'src_in' in it:
                    new['src_in'] = round(it['src_in'] + sec(x - a), 6)
                    new['src_out'] = round(new['src_in'] + sec(y - x), 6)
                if name == 'A1':                        # soft edges where the cold open starts and ends
                    new['fade_in'] = bool(it.get('fade_in')) or x == f0
                    new['fade_out'] = bool(it.get('fade_out')) or y == f1
                front.append(new)
            moved = copy.deepcopy(it)
            moved['rec_f'] = it['rec_f'] + n
            if 'rec_in' in it:
                moved['rec_in'] = round(it['rec_in'] + sec(n), 6)
            rest.append(moved)
        out['tracks'][name] = front + rest
    zooms = []
    for z in timeline.get('zooms') or []:
        x, y = max(z['f0'], f0), min(z['f1'], f1)
        if y > x:
            zooms.append({**z, 'f0': x - f0, 'f1': y - f0, 'cold_open': True})
    out['zooms'] = zooms + [{**z, 'f0': z['f0'] + n, 'f1': z['f1'] + n} for z in timeline.get('zooms') or []]
    for m in out['markers']:
        m['frame'] = m['frame'] + n
        m['at'] = round(m['at'] + sec(n), 4)
    for d in out.get('transitions') or []:
        d['t'] = round(d['t'] + sec(n), 4)
    out['frames'] = timeline['frames'] + n
    out['duration'] = round(sec(out['frames']), 4)
    out['cold_open'] = {**co, 'applied': True}
    return out
