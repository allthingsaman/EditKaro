"""A recording that is only his voice (EK-032 phase 1): a documentary, where the pictures tell the whole story.

    python run.py ingest "voice.wav"            a sound file (.wav .mp3 .m4a .flac .ogg .aac), or a video without a picture
    python run.py ingest "voice.wav" --vertical   ... for a vertical video

  * `ingest` lays the voice, sample for sample, under a plain dark video of the same length (`carrier`), so every later step (the
    cut, Resolve, the exports) works as with any recording, and writes "voice_only": true and "genre": "documentary" into
    project.json (another kind of video: change "genre").
  * Nothing looks for a face: no pictures of him for the reader, no gestures, no face check, no blur question, no zoom, no
    centring, no lines about his face (`no_face`).
  * The pictures are the video, so every second has one. The planner is told so (`planner_lines`), `broll --check` lists every
    stretch without one (`plan_holes`), and `broll --place` closes what is left (`fill`), in this order:
      1. the picture before stays longer, up to 9 seconds;
      2. another part of the same picture, close (a detail);
      3. a card with the date or the place he says there;
      4. a hole: a RED card on the storyboard with a box ("what do you want to see here?"). In the edit itself the pictures
         around it go on, so the finished video is never black.
  * Still pictures always move, in and out by turns, towards what the line is about (stillmove.py).

Settings "voice_only": false = a sound file is refused, as before.
"""
import hashlib
import re
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import ffmpeg, fmt_ts, load_json, probe, rate, safe_name, settings

DARK = '0x0e0f13'                 # the plain picture under the voice
SIZE, FPS = (1920, 1080), Fraction(30)
LONGEST_S, SHORTEST_S = 9.0, 3.0  # one picture is on screen this long at most, and about this long at least
HOLE_S = 0.3                      # a stretch without a picture longer than this is listed
SNAP_S = 1.2                      # a gap this short is closed by the pictures around it
EARLY_S = 2.0                     # a picture may come this long before its words
CARD_S = 4.0                      # a card with a date stays this long
RED = (127, 29, 29)
CARD_TEXT_MAX = 60
PAUSE_S, PAD_S = 1.2, 0.5         # a pause up to this long stays; a longer one is shortened to about a second


def on(doc):
    """Is this project (its timeline or its project.json) only a voice?"""
    return bool((doc or {}).get('voice_only'))


def no_face(timeline):
    """No picture of him to zoom, centre, blur or look at: only a voice, or a game (EK-028)."""
    return on(timeline) or bool((timeline or {}).get('gaming'))


# ---------------------------------------------------------------- the recording

def is_voice(info):
    """A file with sound and no picture (cover art doesn't count), when the setting allows it."""
    return bool(not info.get('width') and info.get('audio')) and settings().get('voice_only', 'auto') is not False


def _pcm(codec):
    """The sound is unpacked, never packed again: 16 bits, or 24 where the file has more."""
    c = str(codec or '')
    return 'pcm_s24le' if any(x in c for x in ('24', '32', 'f32', 'f64', 'flac', 'alac')) else 'pcm_s16le'


def carrier(path, folder, size=SIZE, fps=FPS):
    """The voice under a plain dark video of the same length -> its file (kept; made again only for another file or shape)."""
    path, folder, (W, H), fps = Path(path), Path(folder), size, Fraction(fps)
    info = probe(str(path))
    st = path.stat()
    key = hashlib.md5(f'{path}|{st.st_size}|{int(st.st_mtime)}|{W}x{H}|{fps}'.encode()).hexdigest()[:8]
    out = folder / f'{safe_name(path.stem, "voice")}-{key}.mov'
    if out.exists():
        return out
    folder.mkdir(parents=True, exist_ok=True)
    r = f'{fps.numerator}/{fps.denominator}'
    loop = folder / f'dark-{W}x{H}-{fps.numerator}-{fps.denominator}.mp4'
    n = int(round(10 * fps))                                # ten seconds, repeated without packing them again: an hour in seconds
    ffmpeg('-f', 'lavfi', '-i', f'color=c={DARK}:s={W}x{H}:r={r}', '-frames:v', str(n), '-c:v', 'libx264', '-preset', 'veryfast',
           '-tune', 'stillimage', '-crf', '20', '-g', str(max(1, int(round(fps)))), '-bf', '0', '-pix_fmt', 'yuv420p', str(loop))
    tmp = out.with_name('tmp-' + out.name)
    ffmpeg('-stream_loop', '-1', '-i', str(loop), '-i', str(path), '-map', '0:v:0', '-map', '1:a', '-map_metadata', '-1',
           '-c:v', 'copy', '-c:a', _pcm(info['audio'][0]['codec']), '-t', f"{info['duration']:.6f}", str(tmp))
    tmp.replace(out)
    loop.unlink(missing_ok=True)
    return out


def recording(path, info, pdir, size=None, fps=None):
    """What `ingest` works with for one file: (the file itself, {}) for a video, (its carrier, more facts) for a voice."""
    if not is_voice(info):
        return path, {}
    out = carrier(path, Path(pdir) / 'source', size or SIZE, fps or FPS)
    return str(out), {'voice_file': str(path), 'name': Path(path).name}


def settings_for(project, cfg):
    """The cut's settings for a voice alone: a story teller's pause is part of the story, so only silences over PAUSE_S are shortened,
    and to a breath (PAD_S on each side), not to the quick rhythm of a talking video."""
    if not on(project):
        return cfg
    return {**cfg, 'max_pause': max(PAUSE_S, float(cfg.get('max_pause', 0.6))), 'pad': max(PAD_S, float(cfg.get('pad', 0.25)))}


def ingest_note(sources):
    """The lines `ingest` says about parts that are only a voice; and whether the whole recording is."""
    n = sum(1 for s in sources if s.get('voice_file'))
    if not n:
        return False, []
    if n < len(sources):
        return False, [f'   ! {n} of the {len(sources)} parts are only a voice: their picture is plain dark, so plan a picture for every '
                       'second there']
    return True, ['   only a voice, no picture of you: the pictures tell the story, every second gets one (a documentary; another kind '
                  'of video? project.json "genre")']


# ---------------------------------------------------------------- what the helpers are told

READER_LINE = ('VOICE ONLY: this recording is a voice, there is no picture of him: no sheets, no gestures, no face. Read the words '
               'and the sound marks; "gestures" stays empty.')


def planner_lines(timeline):
    """The B-roll planner's own rules for a voice alone ([] for every other video)."""
    if not on(timeline):
        return []
    return ['VOICE ONLY (these lines come before the usual rules): the recording is only his voice, so the pictures ARE the video.',
            f'  * Every second has a picture, from the first word to the last: one picture per thought, {SHORTEST_S:.0f} to {LONGEST_S:.0f} '
            'seconds each. Give each one "until" (the last words before the next picture); `broll --check` lists what is left without one.',
            '  * All full screen. No keep_face, no face_cover, no corner, side, ring or pile, no gif_slot: there is no face to keep or cover.',
            '  * Mix the kinds: an old painting or photo of the moment, the place as it is today, a page or a letter, an object, a film '
            'scene. At most three of one kind in a row. The same picture twice only on purpose ("again": "P03" on the second).',
            '  * "what" says what the picture must show at that moment, not the topic in general ("Bharat with the sandals on his head", '
            'not "the Ramayan").',
            '  * A feeling or an idea with nothing to show (a question, a lesson): a quiet picture of the same world (a river at dawn, an '
            'empty throne, a lamp), never a random stock clip.']


def polish_line(timeline):
    return ('VOICE ONLY: there is no picture of him: no zooms, no effects at his hands, no side pictures; the pictures move by themselves. '
            'Words on screen only for names, dates and numbers.') if on(timeline) else None


def critic_line(timeline):
    return ('VOICE ONLY: his face is never on screen, that is right. The pictures are the video: look whether each one shows what the '
            'words say there, whether two in a row are too alike, and whether one stays too long.') if on(timeline) else None


def critic_facts(timeline):
    """[(t0, t1, kind, what, fix, ids)]: the seconds without a picture of their own, and planned pictures nobody found."""
    if not on(timeline):
        return []
    out = [(h['t0'], h['t1'], 'card_left', f"no picture of its own at {fmt_ts(h['t0'])}-{fmt_ts(h['t1'])}: {h['said']}",
            'plan a picture for these words (plan.json) and search it', [h['id']]) for h in timeline.get('holes') or []]
    out += [(float(m['at']), float(m['at']) + float(m.get('dur') or 2.0), 'clip_too_short',
             f"{m.get('id')} ({m.get('what')}) was not found: another picture stands in at {fmt_ts(float(m['at']))}",
             'other words for the search, or another picture that shows the same', [m.get('id')])
            for m in timeline['markers'] if m.get('by') == 'broll' and m['color'] == 'purple']
    return out


def page_note(timeline):
    """The line at the top of the storyboard of a voice alone ('' for every other video)."""
    if not on(timeline):
        return ''
    n = len(timeline.get('holes') or [])
    return ('<p><b>Only your voice:</b> the pictures tell the whole story, so every second has one, and each one moves slowly.'
            + (f' <span class="chip" style="background:#7f1d1d">Red cards</span> ({n}) are seconds I have no picture for yet: '
               'write what you want to see there, or paste a link or a file.' if n else '') + '</p>')


# ---------------------------------------------------------------- the plan: every second has a picture

def tidy_plan(items):
    """What makes no sense without a face, put right in the plan: small pictures and rings full screen, "the face stays" and
    GIF slots left out. -> [note]."""
    wide, gone = [], []
    for it in items:
        if it.get('type') in ('keep_face', 'gif_slot'):
            it['dropped'] = 'only a voice: there is no face here'
            gone.append(it.get('id'))
        elif it.get('layout', 'full') != 'full':
            it['layout'] = 'full'
            wide.append(it.get('id'))
    return ([f"only a voice: {', '.join(wide)} made full screen (there is no face beside them)"] if wide else []) + \
        ([f"only a voice: {', '.join(gone)} left out (no face to keep, no place for a GIF)"] if gone else [])


def uncovered(spans, total, least=HOLE_S):
    """The stretches of 0..total longer than `least` that no span covers: [(a, b)]."""
    out, at = [], 0.0
    for a, b in sorted(spans):
        if a - at > least:
            out.append((round(at, 3), round(a, 3)))
        at = max(at, b)
    if total - at > least:
        out.append((round(at, 3), round(total, 3)))
    return out


def stays(items, total):
    """How long each planned picture is on screen: until the next one, LONGEST_S at most (or as long as it was planned)."""
    pics = sorted((float(it['at']), float(it.get('dur') or SHORTEST_S)) for it in items
                  if 'at' in it and not it.get('dropped') and not it.get('removed_by_you'))
    out = []
    for k, (a, d) in enumerate(pics):
        nxt = pics[k + 1][0] if k + 1 < len(pics) else total
        a = 0.0 if k == 0 and a <= EARLY_S else a
        out.append((a, max(a, min(nxt, max(a + LONGEST_S, a + d)))))
    return out


def lines_in(timeline, words, lines, a, b):
    """[(line number, its words)] said between two clean seconds."""
    from .broll import word_kept, word_span
    out = []
    for ln in lines:
        ws = [k for k in range(ln['i0'], ln['i1'] + 1) if word_kept(timeline, words[k])]
        said = [k for k in ws if (s := word_span(timeline, words[k]))[0] is not None and s[1] > a + 0.05 and s[0] < b - 0.05]
        if said:
            out.append((ln['n'], ' '.join(words[k]['w'] for k in said)))
    return out


def plan_holes(pdir, plan, timeline, words=None, lines=None):
    """The stretches the plan leaves without a picture: [(a, b, "L14 \\"...\\"")]."""
    pdir = Path(pdir)
    words = load_json(pdir / 'transcript' / 'words.json') or [] if words is None else words
    lines = load_json(pdir / 'transcript' / 'sentences.json') or [] if lines is None else lines
    lines = list(lines.values()) if isinstance(lines, dict) else lines
    total = float(timeline.get('duration') or 0)
    out = []
    for a, b in uncovered(stays(plan.get('items') or [], total), total):
        said = lines_in(timeline, words, lines, a, b)
        out.append((a, b, '; '.join(f'L{n} "{t}"' for n, t in said) or 'nothing is said'))
    return out


def check_notes(pdir, plan, timeline):
    """`broll --check` for a voice alone: the plan put right, every hole, pictures that stay too long."""
    notes = tidy_plan(plan.get('items') or [])
    for it in plan.get('items') or []:
        if 'at' in it and not it.get('dropped') and it.get('type') not in ('proof', 'map') and float(it.get('dur') or 0) > LONGEST_S + 0.5:
            notes.append(f"{it['id']} at {fmt_ts(it['at'])} stays {float(it['dur']):.0f} s: two pictures there (at most {LONGEST_S:.0f} s each)")
    holes = plan_holes(pdir, plan, timeline)
    for a, b, said in holes:
        notes.append(f'NO PICTURE {fmt_ts(a)}-{fmt_ts(b)} ({b - a:.1f} s): {said}')
    if holes:
        notes.append(f'{len(holes)} stretch(es) without a picture: plan one for each (every second of a voice alone has a picture)')
    return notes


def stretch(wanted, total):
    """Before the clips are fetched: each picture wants to stay until the next one starts (LONGEST_S at most), so a film scene is
    fetched long enough. Changes `wanted` (broll.lay_out's input)."""
    order = sorted(wanted, key=lambda w: w['t0'])
    for k, w in enumerate(order):
        nxt = order[k + 1]['t0'] if k + 1 < len(order) else total
        if k == 0 and w['t0'] <= EARLY_S:
            w['t0'] = 0.0
        end = min(nxt, max(w['t0'] + LONGEST_S, w['t1']))
        if end > w['t1']:
            w['t1'] = end
            w['max'] = max(w['max'], end - w['t0'])
    return wanted


# ---------------------------------------------------------------- closing what is left

def close(spans, total, fps, card=None, details=True):
    """Every frame of 0..total gets a picture. spans: [{'a', 'b' (frames), 'still': bool, 'held': bool (its last picture can stand
    still: a page, a map)}] in time order, never over each other. card(a, b) -> a text for the stretch, or None.
    -> (the spans, a and b changed in place; new ones: [{'a', 'b', 'how': 'detail' | 'held' | 'card' | 'hole' | 'plain', 'of': the
    span it comes from (its number) or None, 'text'}])."""
    F = float(fps)
    longest, snap, early = round(LONGEST_S * F), round(SNAP_S * F), round(EARLY_S * F)
    spans = sorted(spans, key=lambda s: s['a'])
    new = []

    def base(k):
        """The still a detail is taken from: the picture before, else the next one, else the clip before (its last frame)."""
        near = [i for i in (k - 1, k, k - 2) if 0 <= i < len(spans)]
        return next((i for i in near if spans[i]['still']), near[0] if near else None)
    at = 0
    for k in range(len(spans) + 1):
        p = spans[k - 1] if k else None
        q = spans[k] if k < len(spans) else None
        x, y = at, q['a'] if q else total
        if x < y and p and p['still']:                      # 1. the picture before stays longer; 2. a detail of it
            if y - p['a'] <= max(longest, p['b'] - p['a'] + snap):
                p['b'] = x = y
            elif details and y - p['a'] <= 2 * longest and y - x > snap:
                m = min(max(p['b'], p['a'] + (y - p['a']) // 2, y - longest), p['a'] + longest)
                p['b'] = m = max(m, p['b'])
                new.append({'a': m, 'b': y, 'how': 'detail', 'of': k - 1})
                x = y
            else:
                p['b'] = x = max(p['b'], min(y, p['a'] + longest))
        elif x < y and p and p.get('held') and y - x <= round(CARD_S * F):
            new.append({'a': x, 'b': y, 'how': 'held', 'of': k - 1})
            x = y
        if x < y and q and q['still']:                      # the next one comes a little before its words
            room = max(0, longest - (q['b'] - q['a']))
            take = min(y - x, early if k else longest, room if y - x > snap else y - x)
            q['a'] = y = y - take
        if x < y and p and y - x <= snap:                   # a short rest: the picture before stands still that long
            new.append({'a': x, 'b': y, 'how': 'held', 'of': k - 1})
            x = y
        if x < y and details and (i := base(k)) is not None and not any(n['how'] == 'detail' and n['of'] == i for n in new):
            b = min(y, x + longest)
            b = y if y - b <= snap else b
            new.append({'a': x, 'b': b, 'how': 'detail', 'of': i})
            x = b
        if x < y and card and (text := card(x / F, y / F)):
            b = min(y, x + round(CARD_S * F))
            b = y if y - b <= snap else b
            new.append({'a': x, 'b': b, 'how': 'card', 'of': None, 'text': text})
            x = b
        if x < y:
            new.append({'a': x, 'b': y, 'how': 'hole', 'of': base(k)})
        at = max(at, q['b']) if q else total
    return spans, sorted(new, key=lambda n: n['a'])


YEAR = re.compile(r'\b(?:1[0-9]{3}|20[0-4][0-9])\b')


def card_text(said, marks=None):
    """The date or place said in a stretch, for a card (his words only: never one he didn't say), or None. marks: the
    reader's, by line number ("when: 1498 · Kerala")."""
    for n, _ in said:
        kind, what = (marks or {}).get(n) or (None, None)
        if kind == 'when' and what:
            return str(what)[:CARD_TEXT_MAX]
    for _, text in said:
        m = YEAR.search(text)
        if m:
            return m.group(0)
    return None


def last_frame(path, at, out):
    """One frame of a clip as a picture (PNG) -> its path, or None."""
    out = Path(out)
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0.0, at):.3f}', '-i', str(path), '-frames:v', '1', str(out)],
                       capture_output=True)
    return out if out.exists() else None


def words_card(path, text, W, H, colour=(17, 18, 23), head=''):
    """A full-screen card with a few words (a date, or the red card's question) -> its path."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .polish import font_for
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = (1280, round(1280 * H / W / 2) * 2) if W >= H else (720, round(720 * H / W / 2) * 2)
    img = Image.new('RGB', (w, h), colour)
    d = ImageDraw.Draw(img)
    size = w // (11 if len(text) <= 24 else 18 if len(text) <= 60 else 26)
    f, rows, cur = font_for(text, size), [], ''
    for word in text.split():
        if cur and d.textlength(cur + ' ' + word, font=f) > w * 0.84:
            rows.append(cur)
            cur = word
        else:
            cur = (cur + ' ' + word).strip()
    rows = (rows + [cur])[:7]
    step = int(size * 1.35)
    y = h / 2 - step * (len(rows) - 1) / 2 + (h * 0.05 if head else 0)
    if head:
        textdraw.text(img, (w // 2, int(h * 0.16)), head, font_for(head, w // 26), (254, 202, 202), anchor='mm')
    for k, r in enumerate(rows):
        textdraw.text(img, (w // 2, int(y + k * step)), r, f, (255, 255, 255), anchor='mm')
    img.save(path)
    return path


def fill(pdir, timeline, picks=None, words=None, lines=None):
    """Closes every hole on V2 (see `close`), at the end of `broll --place` and `--sketch`. A sketch has cards only: no details
    there, a hole is a red card at once. Holes are kept in timeline["holes"]. -> [line for the report]."""
    if not on(timeline):
        return []
    pdir = Path(pdir)
    words = load_json(pdir / 'transcript' / 'words.json') or [] if words is None else words
    lines = load_json(pdir / 'transcript' / 'sentences.json') or [] if lines is None else lines
    fps, total = rate(timeline['fps']), int(timeline['frames'])
    W, H = int(timeline['width']), int(timeline['height'])
    from .whenwhere import marks as dates
    try:
        marks = {n: ('when', t) for n, t in dates(pdir).items()}
    except Exception:
        marks = {}
    items = {it.get('id'): it for it in (load_json(pdir / 'plan.json', {}) or {}).get('items') or []}
    looks = {p.get('item'): p for p in (picks or {}).get('picks') or []}
    v2 = sorted(timeline['tracks']['V2'], key=lambda x: x['rec_f'])
    sketch = any(v.get('sketch') for v in v2)
    spans = []
    for v in v2:
        m = timeline['media'][v['media']]
        spans.append({'v': v, 'a': v['rec_f'], 'b': v['rec_f'] + v['len_f'], 'still': m.get('kind') == 'still',
                      'held': str(m.get('asset') or '').startswith(('page:', 'map:'))})
        if m.get('kind') == 'still' and not sketch:
            of = looks.get(v.get('plan')) or {}
            look = (items.get(v.get('plan')) or {}).get('look_at') or of.get('look_at')
            if _point(look):
                v['look_at'] = [float(look[0]), float(look[1])]
            v['details'] = [[float(d[0]), float(d[1])] for d in of.get('details') or [] if _point(d)]

    def said(a, b):
        return lines_in(timeline, words, lines, a, b)
    spans, new = close(spans, total, fps, None if sketch else lambda a, b: card_text(said(a, b), marks), details=not sketch)
    for s in spans:
        v = s['v']
        v['rec_f'], v['len_f'] = s['a'], s['b'] - s['a']
        v['rec_in'] = round(float(Fraction(s['a']) / fps), 6)
        if s['still']:
            v['src_in'], v['src_out'] = 0.0, round(float(Fraction(v['len_f']) / fps), 3)
    timeline['holes'], out, count = [], [], {}
    for k, n in enumerate(new, 1):
        a, b = float(Fraction(n['a']) / fps), float(Fraction(n['b']) / fps)
        src = spans[n['of']]['v'] if n['of'] is not None else None
        count[n['how']] = count.get(n['how'], 0) + 1
        v = {'src_in': 0.0, 'src_out': round(b - a, 3), 'rec_in': round(a, 6), 'rec_f': n['a'], 'len_f': n['b'] - n['a'],
             'plan': (src or {}).get('plan') or f'fill-{k}', 'layout': 'full', 'still': True, 'fill': n['how']}
        if n['how'] == 'hole':
            text = '; '.join(f'L{ln} "{t}"' for ln, t in said(a, b)) or 'nothing is said here'
            hid = f'hole-{len(timeline["holes"]) + 1}'
            timeline['holes'].append({'id': hid, 'f0': n['a'], 'f1': n['b'], 't0': round(a, 3), 't1': round(b, 3), 'said': text})
            v['hole'] = hid
        path, near = None, None
        if sketch and n['how'] == 'hole':
            path = words_card(pdir / 'storyboard' / 'sketch' / f"{v['hole']}.png", v_text(text), W, H, RED, 'No picture here yet')
            v.update(plan=v['hole'], sketch=True)
        elif n['how'] == 'card':
            path = words_card(pdir / 'broll' / 'cards' / f"{safe_name(n['text'], 'card')}-{W}x{H}.png", n['text'], W, H)
            v['text'] = n['text']
        elif src:
            near = timeline['media'][src['media']]
            if near.get('kind') == 'still':
                path = near['path']
            else:
                at = src['src_out'] - 1.5 / float(fps)
                key = hashlib.md5(f"{near['path']}|{at:.3f}".encode()).hexdigest()[:10]
                path = last_frame(near['path'], at, pdir / 'broll' / 'cards' / f'last-{key}.png')
        path = path or words_card(pdir / 'broll' / 'cards' / f'plain-{W}x{H}.png', '', W, H)
        if n['how'] in ('detail', 'hole') and not v.get('sketch'):
            used = sum(1 for m in new[:k - 1] if m['of'] == n['of'] and m['how'] in ('detail', 'hole'))
            v['detail'] = list(_detail(path, (src or {}).get('details'), (src or {}).get('look_at'), used))
        mid = f'f{k}'
        timeline['media'][mid] = {'path': str(path), 'kind': 'still', 'asset': (near or {}).get('asset'), 'fps': None, 'duration': None,
                                  'edit_copy': None, **({'sketch': True} if v.get('sketch') else {})}
        name = {'detail': 'another part of it', 'held': 'its last picture stays', 'card': f"a card: {n.get('text')}",
                'hole': 'NO PICTURE OF ITS OWN'}[n['how']]
        timeline['tracks']['V2'].append({'media': mid, **v, 'label': f"{v['plan']} {name}"[:80]})
    timeline['tracks']['V2'].sort(key=lambda x: x['rec_f'])
    told = [f"{count[h]} {w}" for h, w in (('detail', 'more part(s) of a picture'), ('held', 'last picture(s) held a moment'),
                                           ('card', 'card(s) with a date or a place')) if count.get(h)]
    if told:
        out.append('   only a voice: filled between the pictures: ' + ', '.join(told))
    for h in timeline['holes']:
        out.append(f"   NO PICTURE {fmt_ts(h['t0'])}-{fmt_ts(h['t1'])}: {h['said']} (a red card on the storyboard; the pictures around it go "
                   'on in the edit)')
    if not sketch:
        out += twice(timeline, items)
    return out


def v_text(said):
    """The red card's words: what he says there, and the question."""
    said = said if len(said) <= 150 else said[:147].rstrip() + '...'
    return f'{said} What do you want to see here?'


def _point(p):
    try:
        return len(p) >= 2 and all(0.0 <= float(x) <= 1.0 for x in p[:2])
    except (TypeError, ValueError):
        return False


def _detail(path, named, look, k):
    """Where the k-th detail of a picture looks: the judge's points first, then its busiest parts away from what was seen."""
    from . import stillmove
    if named and k < len(named):
        return named[k]
    img = stillmove.read(path)
    spots = stillmove.busiest(img, 4) if img is not None else []
    first = look or (spots[0] if spots else (0.5, 0.5))
    rest = [s for s in spots if abs(s[0] - first[0]) + abs(s[1] - first[1]) > 0.2] or [(0.5, 0.35), (0.35, 0.6), (0.65, 0.6)]
    return rest[(k - len(named or [])) % len(rest)]


def twice(timeline, items):
    """Pictures that come twice without the plan saying so ("again"): [note]."""
    seen, out = {}, []
    for v in sorted(timeline['tracks']['V2'], key=lambda x: x['rec_f']):
        a = timeline['media'][v['media']].get('asset')
        if not a or v.get('fill') or not v.get('still'):
            continue
        if a in seen and seen[a] != v.get('plan') and not (items.get(v.get('plan')) or {}).get('again'):
            out.append(f"   {seen[a]} and {v.get('plan')} show the same picture: another one for {v.get('plan')} (or \"again\": \"{seen[a]}\" "
                       'on it, when that is on purpose)')
        seen.setdefault(a, v.get('plan'))
    return out


def open_frames(timeline):
    """[(first frame, the frame after)] of a voice alone that no clip on V2 covers: it must be empty (`qa` checks it)."""
    out, at = [], 0
    for a, n in sorted((v['rec_f'], v['len_f']) for v in timeline['tracks'].get('V2') or [] if v.get('layout', 'full') == 'full'):
        if a > at:
            out.append((at, a))
        at = max(at, a + n)
    if at < int(timeline['frames']):
        out.append((at, int(timeline['frames'])))
    return out


# ---------------------------------------------------------------- the pictures move (polish --build)

def motion(pdir, timeline, v2, add_media, fps, report):
    """Every still picture on V2 as a slowly moving clip, in and out by turns (polish/moving/, kept while unchanged)."""
    from . import stillmove
    W, H = int(timeline['width']), int(timeline['height'])
    folder = Path(pdir) / 'polish' / 'moving'
    n, keep = 0, set()
    stills = [it for it in v2 if (timeline['media'].get(it['media']) or {}).get('kind') == 'still' and it.get('layout', 'full') == 'full'
              and not it.get('sketch')]
    for k, it in enumerate(stills):
        m = timeline['media'][it['media']]
        frames = int(it['len_f'])
        spare = int(round(0.5 * float(fps)))                # half a second more, for his own trim in Resolve
        still = it.get('fill') == 'held'
        out = stillmove.clip(m['path'], folder, safe_name(f"{it.get('plan') or k}"), W, H, frames + spare, fps, inward=n % 2 == 0,
                             look=it.get('look_at'), detail=it.get('detail'), still=still)
        keep.add(out.name)
        mid = f"mv-{k + 1}"
        add_media(mid, out, 'asset', fps=f'{fps.numerator}/{fps.denominator}', duration=round((frames + spare) / float(fps), 3), width=W,
                  height=H, asset=m.get('asset'))
        it['still_media'], it['media'] = it['media'], mid
        it['src_in'], it['src_out'] = 0.0, round(frames / float(fps), 3)
        n += not still
        if k % 20 == 19:
            print(f'   the pictures move: {k + 1} of {len(stills)}', flush=True)
    for old in folder.glob('*') if folder.is_dir() else []:
        if old.name not in keep:
            old.unlink(missing_ok=True)
    report.append(f'still pictures: {n} moving slowly, in and out by turns')


def last_picture(timeline):
    """What the last frame of the edit shows (its V2 clip), for the freeze at the end; None: his own picture, as ever."""
    if not on(timeline):
        return None
    end = int(timeline['frames'])
    return next((v for v in timeline['tracks'].get('V2') or [] if v['rec_f'] < end <= v['rec_f'] + v['len_f']), None)


# ---------------------------------------------------------------- the storyboard

def hole_events(timeline):
    """A beat for every red card, with its box: (seconds, words, [id])."""
    return [(h['t0'], f"NO PICTURE HERE ({h['t1'] - h['t0']:.1f} s): {h['said']}. What do you want to see? (a link, a file, or words)",
             [h['id']]) for h in timeline.get('holes') or [] if on(timeline)]


def fill_event(it, t, s):
    """The beat of a clip that closes a gap: a detail or a card (a held picture is no beat; a hole has its own)."""
    if it.get('fill') == 'detail':
        return [(t, f"Closer: another part of the same picture ({it.get('plan')}, {s:.1f} s)", [it.get('plan')])]
    if it.get('fill') == 'card':
        return [(t, f"A card: \"{it.get('text')}\" ({s:.1f} s)", [it.get('plan')])]
    return []


def hole_at(timeline, f):
    return next((h for h in timeline.get('holes') or [] if h['f0'] <= f < h['f1']), None)


def draw_hole(img, h):
    """The red card over a still of the storyboard."""
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        p = words_card(Path(d) / 'hole.png', v_text(h['said']), img.width, img.height, RED, 'No picture here yet')
        with Image.open(p) as card:
            return card.convert('RGB').resize(img.size)


