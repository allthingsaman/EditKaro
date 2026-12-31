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
from pathlib import Path

from .common import is_filler, norm_token, part_zero, rate, rate_str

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

def half_inside(w, a, b):
    """A word counts as inside a range when at least half of it is; a word with no length (the speech model
    sometimes gives one, such as a lone "To,") when it is inside at all (1.1.0: it never counted, so it stayed)."""
    d = w['e'] - w['s']
    if d < 1e-3:
        return a <= w['s'] <= b
    return overlap(w['s'], w['e'], a, b) >= 0.5 * d


def words_in(words, rng):
    """(first, last) numbers of the words said in a range of the recording; (i, i - 1) when none is. EK-020: takes.json
    keeps each take's word numbers and its range, and only the range stays true: the spelling of the captions joins
    words ("Hanu man" is one), and every word after them gets another number."""
    a, b = rng[0] - 0.01, rng[1] + 0.01                         # (takes.json rounds to 0.01 s)
    i, j = word_range(words, a, b)
    inside = [k for k in range(i, j) if half_inside(words[k], a, b)]
    return (inside[0], inside[-1]) if inside else (i, i - 1)


def removed_mask(words, ranges):
    """[bool per word]: True when at least half of the word lies inside one of the ranges."""
    out = [False] * len(words)
    starts = [w['s'] for w in words]
    for a, b in ranges:
        lo, hi = word_range(words, a, b, starts)
        for i in range(lo, hi):
            if half_inside(words[i], a, b):
                out[i] = True
    return out


LONE_WORDS = frozenset(('to', 'toh', 'so', 'aur', 'and', 'ya', 'phir', 'fir', 'then', 'matlab', 'yaani', 'lekin',
                        'but', 'ok', 'okay', 'haan', 'acha', 'achha', 'accha'))
LONE_PAUSE = 1.0       # the quiet on its other side, at least this long
LONE_LONGEST = 0.6     # a lone word lasts at most this long


def lone_words(words, gone, hold=()):
    """1.1.0: a short connecting word ("to", "so", "aur") left alone between a removed take and a long pause (1 s or
    more): the start or end of the take, not a line of its own. Kept, it leaves a flash of a piece or keeps the whole
    pause (dead air). [[s, e, word], ...] to remove with the take. Never when the pause is kept on purpose or is
    laughter (hold: [(a, b)])."""
    out, n = [], len(words)
    for i, w in enumerate(words):
        if gone[i] or w['e'] - w['s'] > LONE_LONGEST or norm_token(w['w']) not in LONE_WORDS:
            continue
        took_before = i > 0 and gone[i - 1]
        took_after = i + 1 < n and gone[i + 1]
        prv = next((j for j in range(i - 1, -1, -1) if not gone[j]), None)
        if took_before and not took_after and i + 1 < n and words[i + 1]['s'] - w['e'] >= LONE_PAUSE:
            quiet = (w['e'], words[i + 1]['s'])
        elif took_after and not took_before and prv is not None and w['s'] - words[prv]['e'] >= LONE_PAUSE:
            quiet = (words[prv]['e'], w['s'])
        else:
            continue
        if any(x < quiet[1] and quiet[0] < y for x, y in hold):
            continue
        out.append([w['s'], w['e'], w['w']])
    return out


def _between(lo, hi, want):
    """want, kept inside [lo, hi]; the middle when the room is too small."""
    if lo > hi:
        return (lo + hi) / 2
    return min(hi, max(lo, want))


def removal_regions(words, removals, total, pad_out, pad_in, keep=(), max_pause=None, protect=()):
    """The stretches of the recording a set of removals takes out, snapped to whole words.
    removals: [{"range": [a, b], ...}] in recording seconds. -> [[a, b, removal index], ...] sorted.

    The words decide, not the exact numbers: a word at least half inside a removal goes, the others
    stay whole. Each edge then sits in the quiet between a kept word and a removed one, keeping
    pad_out of air after the kept word before, and pad_in before the kept word after. A removal with
    no word inside (a cough, dead air) is cut as given, but never into a kept word.
    keep: [(a, b)] pauses Claude keeps on purpose (cut.json "keep_pauses"): an edge never reaches into one
    (1.1.0: a beat after the last kept word, such as getting up and leaving after "bye bye", stays).
    max_pause (1.1.0): a removal with no word inside, in a pause longer than this, takes the pause with it
    (`_pause_around`; protect: laughter it never reaches into).
    A removal with "exact" (EK-030, a gaming video) never takes the silence outside its range with it: the game goes on there."""
    gone = removed_mask(words, [r['range'] for r in removals])
    starts = [w['s'] for w in words]
    out = []
    for k, r in enumerate(removals):
        a, b = r['range']
        lo, hi = word_range(words, a, b, starts)
        inside = [i for i in range(lo, hi) if gone[i] and half_inside(words[i], a, b)]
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
            for x, y in keep:                          # a kept pause next to the removal stays whole
                if start < y <= lo_w:
                    start = max(start, y)
                if hi_w <= x < end:
                    end = min(end, x)
            if r.get('exact'):
                start, end = max(start, min(a, lo_w - EDGE_GAP)), min(end, max(b, hi_w + EDGE_GAP))
        else:
            # no word inside (a cough, dead air): the range as given, moved off any word it touches
            start, end = a, b
            lo, hi = word_range(words, a - 1, b + 1, starts)
            for w in words[lo:hi]:
                if w['s'] - INSIDE < start < w['e']:
                    start = w['e'] + EDGE_GAP
                if w['s'] < end < w['e'] + INSIDE:
                    end = w['s'] - EDGE_GAP
            if max_pause is not None:
                start, end = _pause_around(words, gone, starts, start, end, max_pause, pad_out, pad_in,
                                           list(keep) + list(protect))
        start, end = max(0.0, start), min(total, end)
        if end - start > 0.04:
            out.append([round(start, 3), round(end, 3), k])
    out.sort()
    return out


def _pause_around(words, gone, starts, start, end, max_pause, pad_out, pad_in, hold):
    """1.1.0: a removal with no word inside (a clap, a cough) sitting in a long pause takes the pause with it, as
    the pause would have been shortened anyway (a removal between two words stops `pause_cuts` there): pad_out of
    air stays after the kept word before, pad_in before the kept word after. Never into a kept pause or laughter
    (hold); one over the removal itself leaves the removal as given."""
    j = bisect.bisect_left(starts, end - INSIDE)
    nxt = next((words[i] for i in range(j, len(words)) if not gone[i]), None)
    prev = next((words[i] for i in range(j - 1, -1, -1) if not gone[i] and words[i]['e'] <= start + INSIDE), None)
    if not prev or not nxt or nxt['s'] - prev['e'] <= max_pause:
        return start, end
    lo, hi = prev['e'] + pad_out, nxt['s'] - pad_in
    for x, y in hold:
        if x < end and start < y:
            return start, end
        if prev['e'] < y <= start:
            lo = max(lo, y)
        if end <= x < nxt['s']:
            hi = min(hi, x)
    return min(start, lo), max(end, hi)


def head_tail(words, gone, total, keep=()):
    """Dead air before the first kept word and after the last: [[a, b, 'head'|'tail'], ...].
    keep (2.1.0): [(a, b)] stretches kept on purpose (an action with no words): the tail starts after them."""
    kept = [w for w, g in zip(words, gone) if not g]
    if not kept:
        return []
    out = []
    if kept[0]['s'] - LEAD > 0.15:
        out.append([0.0, round(kept[0]['s'] - LEAD, 3), 'head'])
    start = kept[-1]['e'] + TAIL
    for x, y in keep:
        if y > start and x < total:                    # a kept stretch inside the dead air: it starts after it
            start = max(start, y)
    if total - start > 0.15:
        out.append([round(start, 3), round(total, 3), 'tail'])
    return out


# ---------------------------------------------------------------- pauses

def pause_cuts(words, gone, regions, cfg, protect=(), keep=(), around=()):
    """Long pauses (and "um"/"uh" sounds) between kept words, shortened: [[a, b, 'pause'|'filler'], ...].
    protect: [(a, b)] stretches never cut into (laughter); keep: [(a, b)] pauses Claude keeps on purpose.
    around (2.1.0): [(a, b)] actions with no words kept by default: only the action stays, the rest of its pause is
    still shortened (before it and after it)."""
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
        parts = [(c0, c1)]
        for x, y in around:                            # the action stays; what is left of the pause before and after it goes
            parts = [q for p0, p1 in parts for q in (((p0, p1),) if not (x < p1 and p0 < y) else
                                                    ((p0, min(p1, x)), (max(p0, y), p1)))]
        out += [[round(p0, 3), round(p1, 3), kind] for p0, p1 in parts if p1 - p0 >= least]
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


def grid_of(src):
    """The picture rate a part is counted in: its own; the video's for a stretch of the second recording alone (EK-036: a 60 fps screen in a
    30 fps video is no reason for other rates)."""
    return rate(src.get('grid') or src['fps'])


def snap_pieces(stretches, sources, words):
    """Recording-time stretches -> pieces on each file's frame grid:
    [{"part", "f_in", "f_out", "src_in", "src_out", "a", "b"}] (f_* in that file's frames, src_* in that file's
    seconds: a part that is a stretch of its file (1.1.0, `move`) starts at its "in"). An edge that rounding would
    push into a kept word moves out by one frame instead."""
    out = []
    starts = [w['s'] for w in words]
    for a, b, k in split_at_parts(stretches, sources):
        if b - a < MIN_PIECE and not any(w['e'] > a and w['s'] < b for w in
                                         (words[i] for i in range(*word_range(words, a, b, starts)))):
            continue            # a few silent frames left over where a kept pause crosses into the next file: a flash
        src = sources[k]
        fps = grid_of(src)
        off = part_zero(src)                                # where the file starts, in recording time
        first = to_frame(float(src.get('in', 0.0)), fps)
        last = to_frame(float(src.get('in', 0.0)) + src['duration'], fps)
        f_in, f_out = max(first, to_frame(a - off, fps)), min(last, to_frame(b - off, fps))
        near = [words[i] for x in (a, b) for i in range(*word_range(words, x - 0.5, x + 0.5, starts))]
        for w in near:
            if w.get('part', k) != k:
                continue
            ws, we = w['s'] - off, w['e'] - off
            t_in = float(f_in / fps)
            if ws + INSIDE < t_in < we and ws < a - off + 1e-3:
                f_in = max(first, f_in - 1)                  # rounded into the word it starts before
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
        fps = grid_of(sources[p['part']])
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
BREAK_S = 1.0               # 1.1.1: EditKaro's own TV break: colour bars, a beep from 0.1 s
BREAK_VERSION = 1           # (a new look: a new file in the cache)


def tv_break_file():
    """EditKaro's own TV break (1.1.1): 1 s of colour bars with a little noise and a 1 kHz beep, made once by ffmpeg
    into the cache. -> its path, or None when ffmpeg can't make it."""
    import subprocess
    from .common import CACHE
    out = CACHE / f'tv-break-v{BREAK_VERSION}.mp4'
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    beep = r"if(between(t\,0.1\,0.95)\,0.22*sin(2*PI*1000*t)\,0)"
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'smptehdbars=s=1920x1080:r=30:d={BREAK_S}',
                        '-f', 'lavfi', '-i', f'aevalsrc={beep}:s=48000:d={BREAK_S}', '-vf', 'noise=alls=14:allf=t,format=yuv420p',
                        '-ac', '2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-c:a', 'aac', '-b:a', '192k',
                        '-shortest', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return out if r.returncode == 0 and out.exists() and out.stat().st_size > 0 else None


def cold_open_break(tl_fps, quiet=False):
    """1.1.1 (the owner, 2026-12-12: "we have used a hook from later on in the video, but after that hook we want to
    start our video from where it actually starts. So in between there is a hard gap, and on that hard gap we just
    cannot add a simple whoosh sound or simple transition: we need that beep, that television beep"): what plays
    between the cold open and the video's real start. settings "cold_open_break": "tv" (EditKaro's own: colour bars
    and a beep, 1 s), the path of a video of yours with its sound (his: colour bars with a beep), or false (a straight
    cut, as before 1.1.1). -> {'path', 'fps', 'duration', 'len_f', 'yours'} or None."""
    from .common import probe, settings
    want = settings().get('cold_open_break', 'tv')
    if want in (False, None) or str(want).strip().lower() in ('', 'false', 'none', 'off', 'no'):
        return None
    path, yours = None, False
    if str(want).strip().lower() != 'tv':
        f = Path(str(want)).expanduser()
        if f.exists():
            path, yours = f, True
        elif not quiet:
            print(f'   ! settings "cold_open_break": {want} not found: EditKaro\'s own TV break instead')
    path = path or tv_break_file()
    if not path:
        return None
    try:
        info = probe(str(path))
        dur = float(info['duration'])
    except Exception:
        return None
    fps = info.get('avg_frame_rate') or info.get('r_frame_rate') or '30/1'
    return {'path': str(Path(path).resolve()), 'fps': fps, 'duration': round(dur, 4), 'yours': yours,
            'len_f': max(1, int(round(Fraction(dur).limit_denominator(100000) * tl_fps)))}


def cold_open_edges(fa, fb, first_f, last_f, cuts):
    """1.1.1 (the owner's review: "you add an unnecessary zoom clip of mine" at the cold open's end): the cold open's
    padding never runs over a cut into the next take (there it flashed a quarter second of another shot, zoomed) nor
    starts with the end of the take before. fa, fb: its padded first and end frame; first_f, last_f: its first word's
    start and last word's end; cuts: where V1's pieces meet. -> (fa, fb)."""
    fb = min([c for c in cuts if last_f <= c < fb] or [fb])
    fa = max([c for c in cuts if fa < c <= first_f] or [fa])
    return fa, fb


def cold_open_of(hooks):
    """The cold open from its lines, in the order they play. One line: that stretch itself, as always. Several (the
    owner, 2026-12-22: "there is no fix number of lines for the hook. You could use as much as you want"): "parts", one
    after another; len_f is all of them together, f0-f1 and t0-t1 the first one's place in the video."""
    if len(hooks) == 1:
        return dict(hooks[0])
    first = {k: v for k, v in hooks[0].items() if k != 'tail'}      # (a line's own tail stays with its line)
    return {**first, 'len_f': sum(h['len_f'] for h in hooks), 'say': ' ... '.join(h['say'] for h in hooks)[:400],
            'parts': [dict(h) for h in hooks]}


def cold_open_parts(co):
    """The stretches of the clean video a cold open plays, in order: its "parts", or the one it is."""
    return (co or {}).get('parts') or ([co] if co else [])


def front_frames(timeline):
    """Frames before the clean video starts in the Resolve files: the cold open (with its tail, 1.1.4) and its TV break
    (1.1.1); 0 without."""
    co = timeline.get('cold_open') or {}
    return int(co.get('len_f') or 0) + tail_frames(co) + int((co.get('break') or {}).get('len_f') or 0)


def cold_open_tails(co):
    """The bits of the recording heard only in the cold open, one list per hook line: a line's own "tail" (words the
    video itself no longer has: the owner cut them there and wants the opening as it was), and after the last line the
    opening's (1.1.4: a fumble)."""
    parts = cold_open_parts(co)
    out = [list(p.get('tail') or []) for p in parts]
    if (co or {}).get('parts') and co.get('tail'):
        out[-1] += co['tail']
    return out


def tail_frames(co):
    """1.1.4: the frames of the cold open's tails (bits of the recording played there only)."""
    return sum(int(p['len_f']) for t in cold_open_tails(co) for p in t)


def stops_of(timeline, finished=False):
    """EK-040: the places where the video stops for a moment and a short clip plays (a meme that fills the picture, a frozen picture, a
    black card): [{'f' (the clean frame before which it plays), 'len_f', 'path', 'id', 'label'}]. timeline.json never holds their time:
    the preview and the Resolve files put them in, as they do with the cold open, so every clean time stays valid.
    What builds a video needs each one's file. finished: what counts or points into the finished video takes them all, by their length: after a
    clean-up the files are gone, and the finished video still has them (every time was too early by up to two minutes: 29 Dec 2026)."""
    return sorted((s for s in timeline.get('stops') or [] if int(s.get('len_f') or 0) > 0 and (finished or Path(s['path']).exists())), key=lambda s: s['f'])


def stop_frames(timeline, f=None, finished=False):
    """The frames the stops before the clean frame f add (all of them without f). One exactly at f plays before it. finished: see stops_of."""
    return sum(int(s['len_f']) for s in stops_of(timeline, finished) if f is None or s['f'] <= f)


def later(timeline, t):
    """A clean second as the finished video plays it: after the cold open, its TV break and every stop before it."""
    if not timeline.get('fps'):
        return t
    fps = rate(timeline['fps'])
    f = int(round(Fraction(t).limit_denominator(100000) * fps))
    return round(t + float(Fraction(front_frames(timeline) + stop_frames(timeline, f, finished=True)) / fps), 6)


def _around_stops(it, stops, fps, still=False, whole=False):
    """One item with the stops' time put in: moved, or in two where a stop plays inside it. whole: it goes on through them (a sound that
    started before; the logo, which stays as long as the video)."""
    def add(f):
        return sum(int(s['len_f']) for s in stops if s['f'] <= f)
    a, b = it['rec_f'], it['rec_f'] + it['len_f']
    if whole:
        inside = sum(int(s['len_f']) for s in stops if a < s['f'] < b) if still else 0
        new = {**it, 'rec_f': a + add(a), 'len_f': it['len_f'] + inside}
        if inside:
            new['src_out'] = round(float(Fraction(new['len_f']) / fps), 6)
        return [new]
    edges = [a, *sorted({s['f'] for s in stops if a < s['f'] < b}), b]
    out = []
    for k, (x, y) in enumerate(zip(edges, edges[1:])):
        new = {**it, 'rec_f': x + add(x), 'len_f': y - x}
        if len(edges) > 2:
            if still:
                new['src_in'], new['src_out'] = 0.0, round(float(Fraction(y - x) / fps), 6)
            elif 'src_in' in it:
                new['src_in'] = round(it['src_in'] + float(Fraction(x - a) / fps), 6)
                new['src_out'] = round(new['src_in'] + float(Fraction(y - x) / fps), 6)
            if 'fade_in' in it and k:
                new['fade_in'] = True
            if 'fade_out' in it and y != b:
                new['fade_out'] = True
        out.append(new)
    return out


def with_stops(timeline):
    """A copy of the timeline with its stops played (without any: the timeline itself)."""
    import copy
    stops = stops_of(timeline)
    if not stops:
        return timeline
    fps = rate(timeline['fps'])
    out = copy.deepcopy(timeline)

    def add(f):
        return sum(int(s['len_f']) for s in stops if s['f'] <= f)
    for name, items in out['tracks'].items():
        new = []
        for it in items:
            m = out['media'].get(it.get('media'), {})
            still = m.get('kind') == 'still' or str(m.get('path', '')).lower().endswith(IMAGE_EXT)
            new += _around_stops(it, stops, fps, still, whole=name in ('A3', 'V4'))
        if name in ('V1', 'A1'):
            for s in stops:
                at = s['f'] + add(s['f']) - int(s['len_f'])
                new.append({'media': f"stop-{s['id']}", 'src_in': 0.0, 'src_out': round(float(Fraction(s['len_f']) / fps), 6), 'rec_f': at,
                            'len_f': int(s['len_f']), 'stop': s['id'], 'name': 'a stop', 'label': s.get('label') or s['id']})
        out['tracks'][name] = sorted(new, key=lambda x: x['rec_f'])
        for it in out['tracks'][name]:
            if 'rec_in' in it or it.get('stop'):
                it['rec_in'] = round(float(Fraction(it['rec_f']) / fps), 6)
    for s in stops:
        out['media'][f"stop-{s['id']}"] = {'path': s['path'], 'kind': 'break', 'fps': rate_str(fps), 'duration': round(float(Fraction(s['len_f']) / fps), 6),
                                           'edit_copy': None}
    for key in ('zooms', 'voice_levels'):
        if out.get(key):
            out[key] = [{**z, 'f0': x + add(x), 'f1': y + add(x)} for z in out[key]
                        for e in [[z['f0'], *sorted({s['f'] for s in stops if z['f0'] < s['f'] < z['f1']}), z['f1']]] for x, y in zip(e, e[1:])]
    for m in out['markers']:
        k = add(m['frame'])
        m['frame'], m['at'] = m['frame'] + k, round(m['at'] + float(Fraction(k) / fps), 4)
    for d in out.get('transitions') or []:
        d['t'] = round(d['t'] + float(Fraction(add(int(round(d['t'] * float(fps))))) / fps), 4)
    out['frames'] = timeline['frames'] + stop_frames(timeline)
    out['duration'] = round(float(Fraction(out['frames']) / fps), 4)
    out['stops'] = []                                   # (they are in it now)
    return out


def with_cold_open(timeline):
    """A copy of the timeline with the cold open (timeline['cold_open']: a stretch of the clean video, f0-f1, or several,
    "parts") played first: every track's items in it, trimmed and moved to the start, then everything as it was, later by
    the cold open's length. timeline.json itself never holds it (every clean time stays valid); the Resolve files use
    this copy. Without a cold open: the timeline itself."""
    import copy
    co = timeline.get('cold_open')
    if not co:
        return with_stops(timeline)
    clean, timeline = timeline, with_stops(timeline)    # EK-040: the video after the opening, its stops in it; the opening is the
    fps = rate(timeline['fps'])                         # clean one, without them
    spans, n = [], 0                                    # [(from, to, where it plays, its tail)]: one per hook line
    for p, tail in zip(cold_open_parts(co), cold_open_tails(co)):
        spans.append((int(p['f0']), int(p['f1']), n, tail))     # 1.1.4: a tail is a bit of the recording played there
        n += int(p['f1']) - int(p['f0']) + sum(int(x['len_f']) for x in tail)       # only (a fumble; words cut later)
    brk = co.get('break') if co.get('break') and Path(co['break']['path']).exists() else None
    g = int(brk['len_f']) if brk else 0                 # 1.1.1: the TV break between the cold open and the start
    label = (co.get('look') or {}).get('png')           # the teaser look: "COMING UP" (and the logo) in one picture
    label = label if label and Path(label).exists() else None
    drawn = [d for d in co.get('drawn') or [] if Path(d['png']).exists()]       # EK-052: his words over a stream's opening (teaser.lay_words)

    def sec(f):
        return float(Fraction(f) / fps)

    def is_still(it):
        m = timeline['media'].get(it.get('media'), {})
        return m.get('kind') == 'still' or str(m.get('path', '')).lower().endswith(IMAGE_EXT)

    out = copy.deepcopy(timeline)
    for name, items in {**timeline['tracks'], **({'V4': timeline['tracks'].get('V4') or []} if label else {})}.items():
        front, rest = [], []
        for part, (f0, f1, at0, tail) in enumerate(spans):
            tl_n = sum(int(x['len_f']) for x in tail)
            for it in clean['tracks'].get(name) or []:
                a, b = it['rec_f'], it['rec_f'] + it['len_f']
                x, y = max(a, f0), min(b, f1)
                if y <= x or it.get('hook') is False:   # 2.1.0: a graphic marked "hook": false stays out of it
                    continue
                new = copy.deepcopy(it)                 # cold_open: True in the first line, 2, 3 ... in the next ones
                new.update(rec_f=at0 + x - f0, len_f=y - x, rec_in=round(sec(at0 + x - f0), 6),
                           cold_open=part + 1 if part else True)
                if is_still(it):
                    new['src_in'], new['src_out'] = 0.0, round(sec(y - x), 6)
                elif 'src_in' in it:
                    new['src_in'] = round(it['src_in'] + sec(x - a), 6)
                    new['src_out'] = round(new['src_in'] + sec(y - x), 6)
                if name == 'A1':                        # soft edges where the cold open starts and ends
                    new['fade_in'] = bool(it.get('fade_in')) or x == f0
                    new['fade_out'] = bool(it.get('fade_out')) or y == f1
                if new.get('box_cold_open'):            # 1.1.4: a ring in the cold open its own way (the hook as it was)
                    new['box'] = new.pop('box_cold_open')
                    new['ring_style'] = ('pile' if new['box'].get('pile') else 'cover' if new['box'].get('cover')
                                         else 'edge')
                if tail and y == f1 and name == 'V2' and (new.get('ring') or is_still(it)):
                    new['len_f'] += tl_n                 # a ring photo or a picture stays on over the tail
                    if is_still(it):
                        new['src_out'] = round(sec(new['len_f']), 6)
                front.append(new)
            if tail and name in ('V1', 'A1'):           # 1.1.4: the tail after the hook line's last frame
                at = at0 + f1 - f0
                for p in tail:
                    last = front[-1] if front else None
                    if last and last.get('media') == p['media'] and last['rec_f'] + last['len_f'] == at \
                            and abs(float(last['src_out']) - float(p['src_in'])) < 1.5 / float(fps):
                        last['src_out'] = p['src_out']   # it goes straight on in the recording: the same clip, longer
                        last['len_f'] += p['len_f']      # (same zoom; the pieces after keep theirs)
                    else:
                        if last and name == 'A1':
                            last['fade_out'] = False
                        front.append({'media': p['media'], 'src_in': p['src_in'], 'src_out': p['src_out'], 'rec_f': at,
                                      'len_f': p['len_f'], 'rec_in': round(sec(at), 6),
                                      'cold_open': part + 1 if part else True,
                                      'cold_open_tail': True, 'note': 'the cold open\'s tail',
                                      **({'gain_db': p['gain_db']} if p.get('gain_db') else {}),
                                      **({'fade_out': True} if name == 'A1' else {})})
                    at += p['len_f']
        if label and name == 'V4':                      # the teaser's label over all of it, in place of the logo's copies
            front = [{'media': 'teaser-label', 'src_in': 0.0, 'src_out': round(sec(n), 6), 'rec_in': 0.0, 'rec_f': 0,
                      'len_f': n, 'kind': 'logo', 'label': co['look'].get('label') or 'teaser', 'cold_open': True}]
        if drawn and name == 'V3':
            front += [{'media': f'teaser-words-{k}', 'src_in': 0.0, 'src_out': round(sec(d['len_f']), 6), 'rec_in': round(sec(spans[d['part']][2] + d['f0']), 6),
                       'rec_f': spans[d['part']][2] + d['f0'], 'len_f': d['len_f'], 'kind': 'text', 'id': f'opening-{k}', 'text': d['text'], 'label': d['text'][:60],
                       'cold_open': d['part'] + 1 if d['part'] else True} for k, d in enumerate(drawn, 1)]
            front.sort(key=lambda it: it['rec_f'])
        for it in items:
            moved = copy.deepcopy(it)
            moved.pop('box_cold_open', None)
            moved['rec_f'] = it['rec_f'] + n + g
            if 'rec_in' in it:
                moved['rec_in'] = round(it['rec_in'] + sec(n + g), 6)
            rest.append(moved)
        if brk and name in ('V1', 'A1'):                # the TV break: its picture on V1, its beep on A1
            front.append({'media': 'cold-open-break', 'src_in': 0.0, 'src_out': round(min(brk['duration'], sec(g)), 6),
                          'rec_f': n, 'len_f': g, 'rec_in': round(sec(n), 6), 'cold_open_break': True,
                          'name': 'TV break', 'label': 'TV break (after the cold open)'})
        out['tracks'][name] = front + rest
    if brk:
        out['media']['cold-open-break'] = {'path': brk['path'], 'kind': 'break', 'fps': brk['fps'],
                                           'duration': brk['duration'], 'edit_copy': None}
    if label:
        out['media']['teaser-label'] = {'path': label, 'kind': 'still', 'polish': True, 'edit_copy': None}
    for k, d in enumerate(drawn, 1):
        out['media'][f'teaser-words-{k}'] = {'path': d['png'], 'kind': 'still', 'polish': True, 'edit_copy': None}
    zooms = []
    for f0, f1, at0, tail in spans:
        at, same = at0 + f1 - f0, 0                     # a tail that goes straight on keeps the zoom before it ...
        for p in tail:
            if p.get('zoom'):                           # ... another take has its own (polish: your face in the middle)
                zooms.append({**p['zoom'], 'f0': at, 'f1': at + int(p['len_f']), 'cold_open': True})
            else:
                same += int(p['len_f'])
            at += int(p['len_f'])
        for z in clean.get('zooms') or []:
            x, y = max(z['f0'], f0), min(z['f1'], f1)
            if y > x:                                   # (a zoom at the cold open's end goes on over its tail, 1.1.4)
                zooms.append({**z, 'f0': at0 + x - f0, 'f1': at0 + y - f0 + (same if y == f1 else 0),
                              'cold_open': True})
    zooms.sort(key=lambda z: z['f0'])
    s = n + g
    out['zooms'] = zooms + [{**z, 'f0': z['f0'] + s, 'f1': z['f1'] + s} for z in timeline.get('zooms') or []]
    levels = timeline.get('voice_levels')               # 1.1.3: your voice turned down: later too
    if levels:
        out['voice_levels'] = [{**v, 'f0': v['f0'] + s, 'f1': v['f1'] + s} for v in levels]
    for m in out['markers']:
        m['frame'] = m['frame'] + s
        m['at'] = round(m['at'] + sec(s), 4)
    for d in out.get('transitions') or []:
        d['t'] = round(d['t'] + sec(s), 4)
    out['frames'] = timeline['frames'] + s
    out['duration'] = round(sec(out['frames']), 4)
    out['cold_open'] = {**co, 'applied': True}
    return out
