"""The teaser look (the owner, 2026-12-23: "at the starting, you could add something like coming up or preview text and
use black and white template for that ... so it looks like that it is just a teaser for what is coming after the beep").

cut.json's opening (a cold open) may have a look:
    "look": {"style": "bw", "label": "COMING UP"}
The hook lines then play in black and white (a little more contrast, soft dark corners) with the label at the top left,
until the TV break; the video itself starts in full colour. The words on screen, the effects and the logo keep their
colours. Only the copies in front change: the same lines at their own places later stay as they are.

In the Resolve files the opening's clips on V1 and V2 point at black-and-white copies (resolve/teaser/), one per clip, so
every zoom, trim and box stays editable; the label is one picture on V4 with the logo in it. The saved preview and the
storyboard show it too.

EK-019 (his yes, 2026-12-23: "For me, take it as default. If another user just use it, they can just remove it if they
don't want it ... If the video is like longer than 10 minutes, then we will use that"): a cold open with no "look" of its
own gets this look by itself when the video is longer than settings "teaser_min_s" (600 s); the label in the language of
the words on screen. "look": {"style": "none"} keeps one opening plain, settings "teaser_look": "none" every one. An
opening built before this stays as he saw it (look_for).

EK-052: in a stream's video a viewer meets these seconds with a loud game under them. A line in which words were hard to hear, or that is said
under a loud game, gets its words on screen, and so does his strongest line (`lay_words`; the letters of the video's own words, one line at a time,
never what the game writes itself). A part of cut.json's opening decides for itself: "words": true, false, or the right words. Settings
"teaser_words": false = none. A film review's opening is as it was.
"""
import copy
import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path

STYLES = ('bw', 'none')
LABEL_MAX = 24
LABELS = {'english': 'COMING UP', 'hinglish': 'COMING UP', 'hindi': 'आगे देखिए'}      # as he would say it on screen
TEASER_MIN_S = 600.0
PLAIN = {'style': 'none'}
CONTRAST = 1.12
VIGNETTE = 'PI/5.5'
FILTER = f'hue=s=0,eq=contrast={CONTRAST},vignette={VIGNETTE}'
VERSION = 1
PICTURES = ('.png', '.jpg', '.jpeg', '.webp')
WORDS_CHARS = 34               # so many letters stand there at a time
WORDS_HIGH = 0.085             # their height, a share of the picture's
WORDS_STAY_S = 0.3             # a line stays this much longer than it is said
WORDS_LEAST_S = 0.6
GAME_TALKS_S = 8.0            # the game's characters speak when they are read this near
HARD_DB, HARD_NEAR_S = 6.0, 4.0        # hard to hear: the game around the line is less than this quieter than he is


def problems(look):
    """What is wrong with cut.json's opening "look" (a list of sentences)."""
    if look is None:
        return []
    if not isinstance(look, dict) or look.get('style', 'bw') not in STYLES:
        return [f'opening: "look" is {{"style": "bw", "label": "COMING UP"}} (style: {" or ".join(STYLES)})']
    if not isinstance(look.get('label', ''), str) or len(look.get('label', '')) > LABEL_MAX:
        return [f'opening: the look\'s "label" is a few words (at most {LABEL_MAX} letters), or "" for none']
    return []


def default_look(pdir, seconds):
    """The look of a cold open that names none, by the settings and the video's length: {"style": "bw", "label"} or PLAIN."""
    from .common import settings
    from .screentext import chosen
    cfg = settings()
    least = cfg.get('teaser_min_s', TEASER_MIN_S)
    least = float(least) if isinstance(least, (int, float)) and not isinstance(least, bool) else TEASER_MIN_S
    if cfg.get('teaser_look', 'bw') != 'bw' or seconds <= least:
        return dict(PLAIN)
    return {'style': 'bw', 'label': LABELS[chosen(pdir)[0]]}


def look_for(pdir, op, seconds, before=None):
    """The look for cut.json's opening op in a video this long: its own "look", else the default. None: an opening of the
    same lines that was built before there was a default (before: that timeline's cold open, with no "look" at all) stays
    as he saw it."""
    from .timeline import cold_open_parts
    if op.get('look') is not None:
        return dict(op['look']) or dict(PLAIN)
    if before and 'look' not in before:
        now = [[p.get('from'), p.get('to')] for p in op.get('parts') or [op]]
        if [list(p.get('lines') or []) for p in cold_open_parts(before)] == now:
            return None
    return default_look(pdir, seconds)


def plan_line(pdir, opening):
    """The plan's line about a cold open's look, for his yes ('' when it stays plain)."""
    from .common import load_json
    seconds = float((load_json(Path(pdir) / 'timeline.json', {}) or {}).get('duration') or 0.0)
    if (opening or {}).get('kind') != 'cold_open' or problems(opening.get('look')):
        return ''
    look = look_of({'cold_open': {'look': look_for(pdir, opening, seconds)}})
    if not look:
        return ''
    how = [*(['black and white'] if look.get('style') == 'bw' else []), *([f"\"{look['label']}\" at the top"] if look.get('label') else [])]
    return f"  It looks like a teaser ({', '.join(how)}) until the video itself starts."


def look_of(timeline):
    """The cold open's look, or None (no cold open, no look, or a look that changes nothing)."""
    look = (timeline.get('cold_open') or {}).get('look')
    return look if look and (look.get('style') == 'bw' or str(look.get('label') or '').strip()) else None


def black_and_white(timeline):
    return (look_of(timeline) or {}).get('style') == 'bw'


def label_png(path, text, W, H, logo=None, colours=None):
    """The label at the top left (a small block in the video's accent colour, a dark one with the words), frame-sized and
    see-through, with the logo's picture under it when there is one."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .colours import EDITKARO, to_rgb
    from .polish import SAFE, font_for
    c = {r: to_rgb(v) for r, v in EDITKARO.items()}
    c.update({r: tuple(v) for r, v in (colours or {}).items() if r in c and v})
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if logo and Path(logo).exists():
        img.alpha_composite(Image.open(logo).convert('RGBA').resize((W, H)))
    text = str(text or '').strip()
    if text:
        d = ImageDraw.Draw(img)
        size = int((W * 0.05) if H > W else H * 0.042)
        font = font_for(text, size)
        tw = textdraw.length(d, text, font)
        asc, desc = font.getmetrics()
        pad = int(size * 0.5)
        x, y, h = int(W * SAFE), int(H * SAFE * 1.2), int(asc + desc + 0.8 * pad)
        d.rectangle([x, y, x + h, y + h], fill=c['accent'][:3] + (255,))
        m = h * 0.31                                    # a "play" triangle in the block
        d.polygon([(x + m * 1.15, y + m), (x + m * 1.15, y + h - m), (x + h - m * 0.85, y + h / 2)],
                  fill=c['background'][:3] + (255,))
        d.rectangle([x + h, y, x + h + int(tw + 2 * pad), y + h], fill=c['background'][:3] + (235,))
        textdraw.text(img, (x + h + pad, y + (h - asc - desc) / 2), text, font, c['text'][:3] + (255,))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return Path(path)


def lay_label(pdir, timeline, logo=None, colours=None):
    """Draws the label for this timeline's cold open and keeps its path in timeline["cold_open"]["look"]["png"]."""
    look = look_of(timeline)
    if not look:
        return None
    if not str(look.get('label') or '').strip():
        look.pop('png', None)
        return None
    from .common import name_by_content                 # EK-020: another label (or logo, or colours): another file
    out = Path(pdir) / 'polish' / 'overlays' / 'teaser-label.png'
    look['png'] = str(name_by_content(label_png(out, look['label'], int(timeline['width']), int(timeline['height']), logo,
                                                colours)))
    return look['png']


# ---------------------------------------------------------------- EK-052: the words of the opening's lines

def words_wish(x):
    """What is wrong with a part's "words" ('' = fine)."""
    return '' if x is None or isinstance(x, (bool, str)) else 'opening: a part\'s "words" is true (his words on screen), false (none) or the right words themselves'


def place_wish(x):
    """What is wrong with a part's "words_at" ('' = fine)."""
    from .fun import PLACES
    return '' if x is None or x in PLACES else f'opening: a part\'s "words_at" is where his words stand: {", ".join(PLACES)}'


def under_the_game(g, said, a, b):
    """Is the game (g: opening.of_video) about as loud as he is, around a line at a..b of the recording? said: [(from, to)] of every word."""
    import numpy as np
    from .opening import R
    n = len(g['loud'])
    talk = np.zeros(n, bool)
    for x, y in said:
        talk[max(0, int(x * R) - 1):int(y * R) + 2] = True
    if any(k in ('explosion', 'crash', 'shots', 'scream') and x < b and y > a for x, y, k, *_ in g['sounds']):
        return True
    ts = np.arange(n) / R
    his, gaps = g['loud'][talk & (ts >= a) & (ts <= b)], g['loud'][~talk & (ts >= a - HARD_NEAR_S) & (ts <= b + HARD_NEAR_S)]
    return bool(len(his) >= 2 and len(gaps) >= 4 and np.percentile(gaps, 75) >= np.median(his) - HARD_DB)


def is_his(text, rec, story):
    """Is a line at second rec of the recording most likely his, and not said by somebody in the game? story: [(t, line)] of what the game writes when its
    characters speak. The same words there: theirs. Only small words ("hai"): no line. Hindi in it: his. Only English while they talk around it: nobody can tell, so nothing is written."""
    from .common import has_devanagari, norm_token
    from .unclear import ordinary, small
    mine = [t for t in (norm_token(w) for w in str(text).split()) if t]
    near = [{norm_token(w) for w in ln.split()} for t, ln in story if abs(t - rec) <= GAME_TALKS_S]
    if all(small(t) for t in mine) or any(len(set(mine) & ln) >= 0.6 * len(set(mine)) for ln in near):
        return False
    known = ordinary()
    hindi = (known['hi'] | known['small-hi']) - known['en'] - known['small-en']
    return not near or any(t in hindi or has_devanagari(t) for t in mine)


def word_lines(pdir, timeline):
    """The lines of a stream's opening that stand on screen: [{'part', 'a', 'b' (clean seconds), 'text', 'why'}] in the order they play."""
    from . import hearagain, teaserwords
    from .common import for_new
    out, by_page, sure = [], for_new(pdir, 'teaser_pages'), hearagain.sure(pdir, timeline)
    for r in standing(pdir, timeline):
        wish, unsure = r['wish'], [w for w in r['unsure'] if w not in sure.get(r['k'], ())]
        own = isinstance(wish, str) and wish.strip()
        lines = r['lines'] if not own else own_words(wish, r) if not by_page else teaserwords.pages(teaserwords.timed(wish, r['heard'], float(r['p']['t0']) + 0.1, float(r['p']['t1'])), WORDS_CHARS)
        out += [{'part': r['k'], 'a': a, 'b': b, 'text': text, 'why': r['why'], **({'unsure': unsure} if unsure and not wish else {})} for a, b, text in lines]
    return out


def standing(pdir, timeline):
    """The opening's parts whose line stands on screen: [{'k' (the part), 'p', 'lines', 'mine' (its words), 'his' (those of his own lines), 'wish', 'heard',
    'why', 'unsure'}]."""
    from . import captions, gamescan, opening, teaserwords
    from .common import for_new, load_json, settings
    from .gamecut import screen_lines
    from .timeline import cold_open_parts
    from .unclear import doubtful, small
    pdir, parts = Path(pdir), cold_open_parts(timeline.get('cold_open'))
    project = load_json(pdir / 'project.json', {}) or {}
    if not parts or not project.get('stream') or settings().get('teaser_words', True) is False:
        return []
    words, table = load_json(pdir / 'transcript' / 'words.json') or [], captions.spelling(pdir)
    kept, g = captions.kept_words(timeline, words, no_length=True), opening.of_video(pdir)
    at = {id(w): k for k, w in enumerate(words)}
    story = screen_lines((gamescan.fresh(pdir, 'scan.json') or {}).get('shows') or [])[0]
    rows, by_page = [], for_new(pdir, 'teaser_pages')
    for k, p in enumerate(parts):
        here = [(a, b, w) for a, b, w in kept if a >= p['t0'] - 0.12 and b <= p['t1'] + 0.12]
        mine = [w for _, _, w in here if w.get('caption') is not False]
        said = [(p.get('words') is True or is_his(text, rec, story), a, b, text, rec) for a, b, text, rec in captions.cues(timeline, mine, WORDS_CHARS, table=table, src=True)]
        lines = [(a, b, text) for his, a, b, text, _ in said if his]
        own = [w for a, b, w in here if w.get('caption') is not False and (p.get('words') or any(x - 0.01 <= a and b <= y + 0.01 for x, y, _ in lines))]
        rows.append({'k': k, 'p': p, 'mine': mine if lines else [], 'his': own, 'lines': lines, 'wish': p.get('words'), 'heard': [(a, b, w['w']) for a, b, w in here]})
        if by_page and lines and not isinstance(p.get('words'), str):
            for n in range(1, len(said)):                   # (a line that was too long: its last words, "hai bhai", are still his)
                (his, _, end, before, _), (mine_too, start, *_) = said[n - 1], said[n]
                if his and not mine_too and start - end < captions.GAP_S and not before.rstrip('"\'”’)').endswith(tuple(captions.END_PUNCT)) and (len(rest := said[n][3].split()) <= 2 or all(small(w) for w in rest)):
                    said[n] = (True, *said[n][1:])
            rows[-1]['lines'] = [x for run in runs_of(said, here, table) for x in teaserwords.pages(run, WORDS_CHARS)]

    def loud(r):
        a, b = r['mine'][0]['s'], r['mine'][-1]['e']
        return float(max(g['loud'][int(a * opening.R):int(b * opening.R) + 1], default=-90.0)) if g else -r['k']
    own = [r for r in rows if len(r['mine']) >= 2 and r['wish'] is not False]
    best = max(own, key=loud)['k'] if own else None
    out = []
    for r in rows:
        mine, wish = r['mine'], r['wish']
        if wish is False or not mine and not isinstance(wish, str):
            continue
        unsure = [w['w'] for w in mine if doubtful(words, at[id(w)])]
        why = ('asked' if wish else 'hard to hear' if unsure or mine and g and under_the_game(g, [(w['s'], w['e']) for w in words], mine[0]['s'], mine[-1]['e'])
               else 'your strongest line' if r['k'] == best else '')
        if why:
            out.append({**r, 'why': why, 'unsure': unsure})
    return out


def runs_of(said, here, table):
    """The words of the lines that are his, [[(from, to, word)]], one list per stretch without somebody else's line in it. said: [(his, from, to, text, recording second)] of
    `captions.cues`; here: [(from, to, word)] of the part."""
    from . import captions
    from .common import settings
    script, out, k, before = settings().get('captions_script', 'as_heard'), [], -1, False
    for a, b, w in here:
        if w.get('caption') is False:
            continue
        while k + 1 < len(said) and said[k + 1][4] is not None and said[k + 1][4] <= w['s'] + 1e-6 and a >= said[k + 1][1] - 0.01:
            k += 1
        if his := k >= 0 and said[k][0]:
            if not before:
                out.append([])
            out[-1].append((a, b, captions._word(w, script, table)))
        before = his
    return out


def own_words(text, r):
    """His words as Claude wrote them down, over the time the line is said (or the whole part): [(from, to, text)]. As before 2027; now: teaserwords.py."""
    a, b = (r['lines'][0][0], r['lines'][-1][1]) if r['lines'] else (float(r['p']['t0']) + 0.1, float(r['p']['t1']))
    rows, whole = [], max(1, len(text.split()))
    for w in text.split():
        if rows and len(rows[-1]) + 1 + len(w) <= WORDS_CHARS:
            rows[-1] += ' ' + w
        else:
            rows.append(w)
    out, done = [], 0
    for row in rows:
        n = len(row.split())
        out.append((a + (b - a) * done / whole, a + (b - a) * (done + n) / whole, row))
        done += n
    return out


def lay_words(pdir, timeline):
    """Draws the opening's words and keeps them in timeline["cold_open"]["drawn"]: [{'part', 'f0' (from its part's start), 'len_f', 'png', 'text', 'why'}].
    Where a text of the edit stands already, nothing more is written."""
    from .common import name_by_content, rate
    from .fun import PLACES, WHO, avoid_at, spot
    from .fundraw import spoken_picture
    from .timeline import cold_open_parts
    co = timeline.get('cold_open')
    if not co:
        return []
    co.pop('drawn', None)
    rows = word_lines(pdir, timeline)
    if not rows:
        return []
    from PIL import Image
    W, H, fps, parts, out = int(timeline['width']), int(timeline['height']), float(rate(timeline['fps'])), cold_open_parts(co), []
    for n, r in enumerate(rows):
        p = parts[r['part']]
        after = next((x['a'] for x in rows[n + 1:] if x['part'] == r['part']), p['t1'])
        f0 = max(int(p['f0']), int(r['a'] * fps))
        f1 = min(int(p['f1']), int(after * fps), int(max(r['b'] + WORDS_STAY_S, r['a'] + WORDS_LEAST_S) * fps))
        if f1 - f0 < 0.2 * fps or any(it['rec_f'] < f1 and it['rec_f'] + it['len_f'] > f0 and it.get('hook') is not False for it in timeline['tracks'].get('V3') or []):
            continue
        pic = Image.fromarray(spoken_picture(r['text'], W, H, WORDS_HIGH if W >= H else 0.045, WHO['you'], 0.72 if W >= H else 0.86))
        cx, cy = spot(pic.width / W, pic.height / H, *(([], [PLACES[p['words_at']]]) if p.get('words_at') in PLACES else
                                                      (avoid_at(timeline, r['a'], r['b'] - r['a'], []), [PLACES[x] for x in ('bottom', 'bottom-west', 'top')])))
        frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        frame.alpha_composite(pic, (max(0, int(cx * W - pic.width / 2)), max(0, int(cy * H - pic.height / 2))))
        f = Path(pdir) / 'polish' / 'overlays' / f'teaser-words-{len(out) + 1}.png'
        f.parent.mkdir(parents=True, exist_ok=True)
        frame.save(f)
        out.append({'part': r['part'], 'f0': f0 - int(p['f0']), 'len_f': f1 - f0, 'png': str(name_by_content(f)), 'text': r['text'], 'why': r['why'], **({'unsure': r['unsure']} if r.get('unsure') else {})})
    if out:
        co['drawn'] = out
    return out


def words_lines(drawn):
    """What `cut` and `polish` say of them."""
    if not drawn:
        return []
    out = ['the opening\'s words on screen: ' + '; '.join(f"\"{d['text']}\" ({d['why']})" for d in drawn)]
    if unsure := list(dict.fromkeys(w for d in drawn for w in d.get('unsure') or [])):
        out.append(f"! read them once: {', '.join(unsure)} was hard to hear. The right words, or none: cut.json, that part of the opening: \"words\": \"...\" or false")
    return out


def words_at(timeline, t):
    """The pictures of the words that stand there at clean second t of the opening."""
    from .common import rate
    from .timeline import cold_open_parts
    co = timeline.get('cold_open') or {}
    if not co.get('drawn'):
        return []
    f, parts = int(t * float(rate(timeline['fps'])) + 1e-6), cold_open_parts(co)
    return [d['png'] for d in co['drawn'] if parts[d['part']]['f0'] + d['f0'] <= f < parts[d['part']]['f0'] + d['f0'] + d['len_f'] and Path(d['png']).exists()]


def grey(img):
    """A Pillow picture in the teaser's black and white (the storyboard's still)."""
    from PIL import ImageEnhance, ImageOps
    alpha = img.getchannel('A') if img.mode == 'RGBA' else None
    out = ImageEnhance.Contrast(ImageOps.grayscale(img.convert('RGB')).convert('RGB')).enhance(CONTRAST)
    if alpha is not None:
        out.putalpha(alpha)
    return out


def _copy_still(src, folder):
    from PIL import Image, ImageOps
    key = hashlib.sha1(f'{Path(src).resolve()}|{Path(src).stat().st_mtime_ns}|{VERSION}'.encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'bw-{key}.png'
    if not out.exists():
        grey(ImageOps.exif_transpose(Image.open(src))).save(out)
    return out


def _copy_video(src, a, b, fps, folder, enc_args):
    """[a, b] of a video in black and white, with its sound, at fps. Made once; None when it could not be made."""
    st = Path(src).stat()
    key = hashlib.sha1(f'{Path(src).resolve()}|{st.st_size}|{st.st_mtime_ns}|{a:.4f}|{b:.4f}|{fps}|{FILTER}|{VERSION}'
                       .encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'bw-{key}.mp4'
    if out.exists() and out.stat().st_size > 0:
        return out
    part = out.with_suffix('.part.mp4')
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.4f}', '-i', str(src), '-t', f'{b - a:.4f}',
                        '-map', '0:v:0', '-map', '0:a:0?', '-vf',
                        f'fps={fps.numerator}/{fps.denominator},{FILTER},format=yuv420p', *enc_args,
                        '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', str(part)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0 or not part.exists():
        part.unlink(missing_ok=True)
        print('   ! the teaser: one clip could not be made black and white: '
              + ((r.stderr or '').strip().splitlines() or ['?'])[-1][:200])
        return None
    part.replace(out)
    return out


def with_look(timeline, folder, enc_args=None):
    """A copy of the timeline (with its cold open in front: timeline.with_cold_open) whose opening clips on V1 and V2
    point at black-and-white copies. -> (timeline, how many)."""
    from .common import rate
    from .export import media_for, picture_for
    if not black_and_white(timeline) or not (timeline.get('cold_open') or {}).get('applied'):
        return timeline, 0
    if enc_args is None:
        from .render import video_encoder
        enc_args = video_encoder('auto', int(timeline['height']), 'teaser')[0]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tl = copy.deepcopy(timeline)
    tl_fps = rate(tl['fps'])
    n = 0

    def clips():
        """(track, number, clip, its media, where it is a video: what _copy_video needs, else None)"""
        for name in ('V1', 'O1', 'O2', 'V2'):           # (O1, O2: EK-029, the second recording)
            for k, it in enumerate(tl['tracks'].get(name) or []):
                if not it.get('cold_open') or it.get('placeholder') or it.get('enabled') is False:
                    continue
                m = tl['media'][it['media']]
                src, a, _, fps, _ = (picture_for if name != 'V2' else media_for)(tl, it, False)
                ln = float(Fraction(int(it['len_f'])) / tl_fps)
                if m.get('kind') == 'still' or Path(src).suffix.lower() in PICTURES:
                    yield name, k, it, m, src, ln, None
                else:
                    f = tl_fps if name != 'V2' else fps
                    yield name, k, it, m, src, ln, (str(src), float(a), float(a) + ln + 2 / float(f), f)
    # EK-016: the videos first, three at a time (each one once); then every clip takes its own
    from . import card
    all_clips = list(clips())
    todo = list(dict.fromkeys(c[-1] for c in all_clips if c[-1]))
    made = dict(zip(todo, card.together(lambda j: _copy_video(*j, folder, enc_args), todo, min(3, card.at_once()))))
    for name, k, it, m, src, ln, job in all_clips:
        if not job:
            got = {'path': str(_copy_still(src, folder)), 'kind': 'still'}
        else:
            f, out = job[-1], made[job]
            if not out:
                continue
            got = {'path': str(out), 'fps': f'{f.numerator}/{f.denominator}', 'offset': None,
                   'duration': round(ln + 2 / float(f), 4)}
        if name != 'V2':                                # the picture only: its sound (A1) stays the recording's
            it['picture'] = {**got, 'from': it['src_in']}
        else:
            mid = f"bw-{it['media']}-{k}"
            tl['media'][mid] = {**m, **got, 'edit_copy': None}
            if m.get('kind') != 'still':
                it['src_in'], it['src_out'] = 0.0, round(ln, 6)
            it['media'] = mid
        n += 1
    return tl, n
