"""The storyboard (0.7.0): choose a direction and an opening, then see the whole edit as stills before the long render.

    python run.py storyboard <project> --choices      the input for Claude's 3 directions and 3 openings
    python run.py storyboard <project> --check        checks storyboard/choices.json
    python run.py storyboard <project> --pick D2 O3   the owner's choice: project.json "direction", cut.json "opening"
                                                      (then `cut` again, and B-roll and polish as usual)
    python run.py storyboard <project>                the beats, a still per beat, storyboard/storyboard.html
    python run.py storyboard <project> --approve      the owner said "approved": render may start
    python run.py storyboard <project> --status
    python run.py storyboard <project> --first        2.1.0: the first storyboard, before any search (firstboard.py)
    python run.py storyboard <project> --first --approve   his "go ahead": the researchers and the search may start

Directions are how the edit feels (tight and punchy, calm and personal, documentary ...): the B-roll and polish
planners read the chosen one before the style card's amounts. Openings: as recorded, start at a later line (the
warm-up before it is cut), or a cold open (a strong later line played first, and again in its place).

A beat is a moment where something changes on screen or in the sound: the opening, a section, a B-roll, a punch-in,
a pop-up, a sound effect, a missing picture, a dip, the outro (events within 1 s are one beat). Each still is drawn
from the raw video with the planned picture, zoom, text and logo on it (Pillow: no render).

`render` waits for the approval when the edit has B-roll or finishing touches. The way back: `render --anyway`
("just render it"), or settings.json "storyboard": false.
"""
import argparse
import datetime
import hashlib
import html
import json
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import die, fmt_ts, load_json, project_dir, rate, save_json, settings

FIELDS = {'pace': ('tight', 'normal', 'loose'), 'zooms': ('none', 'few', 'card', 'more'),
          'text': ('none', 'few', 'card', 'more'), 'sfx': ('none', 'few', 'card', 'more'),
          'music': ('none', 'intro_outro', 'card', 'more'), 'broll': ('less', 'card', 'more')}
KINDS = ('as_recorded', 'start_at', 'cold_open')
START_S, START_LINES = 180.0, 40     # the input shows the first 3 minutes (at most 40 lines) ...
END_S, END_LINES = 60.0, 15          # ... the last minute ...
LIVELY_N = 20                        # ... and the 20 liveliest lines in between (cold-open candidates)
LOUD_DB = 3.0                        # a line this much louder than the video's middle line counts as lively
COLD_OPEN_S = (3.0, 40.0)            # a cold open is 3-40 s long ...
COLD_OPEN_FROM_S = 15.0              # ... and comes from later than the first 15 s (else it is the start itself)
START_AT_MAX_S = 120.0               # opening on a later line cuts at most the first 2 minutes
BEAT_JOIN_S = 1.0                    # events within 1 s are one beat
STILL_W = 640


def sb_dir(pdir):
    d = Path(pdir) / 'storyboard'
    d.mkdir(exist_ok=True)
    return d


def _rows(pdir, timeline):
    from .polish import _lines
    return _lines(pdir, timeline)


# ---------------------------------------------------------------- the choices

def _energy(pdir, words, rows):
    """Each line's loudness in dB (the 16 kHz sound), or {} without it."""
    try:
        import numpy as np
        import soundfile as sf
        audio, sr = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')
    except Exception:
        return {}
    out = {}
    for ln, ws, a, b in rows:
        x = audio[int(words[ws[0]]['s'] * sr):int(words[ws[-1]]['e'] * sr)]
        if len(x) > sr // 10:
            out[ln['n']] = 20 * float(np.log10(float(np.sqrt(np.mean(x.astype('float64') ** 2))) + 1e-9))
    return out


def choices_input(pdir, quiet=False):
    """storyboard/choices-input.txt: what Claude reads to offer 3 directions and 3 openings."""
    from .common import kind_line
    from .polish import card, card_lines
    from .studio import rules_line
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    words, rows = _rows(pdir, timeline)
    if not rows:
        die('no kept lines in the clean cut')
    total = float(timeline['duration'])
    db = _energy(pdir, words, rows)
    mid = sorted(db.values())[len(db) // 2] if db else 0.0
    laughs = (load_json(pdir / 'sounds.json', {}) or {}).get('laughter') or []

    def tags(ln, ws):
        out = []
        a, b = words[ws[0]]['s'], words[ws[-1]]['e']
        if any(e[0] < b and e[1] > a - 1.0 for e in laughs):
            out.append('laughter')
        if ln['n'] in db and db[ln['n']] - mid >= LOUD_DB:
            out.append(f"loud +{db[ln['n']] - mid:.0f} dB")
        if '?' in ' '.join(words[k]['w'] for k in ws):
            out.append('question')
        return out

    def row(r):
        ln, ws, a, b = r
        t = tags(ln, ws)
        return (f"L{ln['n']:<4} {fmt_ts(a)}-{fmt_ts(b)}" + (f" [{', '.join(t)}]" if t else '')
                + f"  \"{' '.join(words[k]['w'] for k in ws)}\"")

    start = [r for r in rows if r[2] < START_S][:START_LINES]
    end = [r for r in rows if r[3] > total - END_S and r not in start][-END_LINES:]
    middle = [r for r in rows if r not in start and r not in end]

    def score(r):
        ln, ws = r[0], r[1]
        t = tags(ln, ws)
        return (db.get(ln['n'], mid) - mid) + 6 * ('laughter' in t) + 2 * ('question' in t)
    lively = sorted(sorted(middle, key=score, reverse=True)[:LIVELY_N], key=lambda r: r[2])
    lively = [r for r in lively if score(r) > 1.5]
    c, niche = card(pdir)
    film = (load_json(pdir / 'project.json', {}) or {}).get('film') or {}
    L = [kind_line(pdir), card_lines(c, niche), f'RULES: {rules_line(pdir)}',
         f"FILM: {film.get('title') or '(none set)'}",
         f'LENGTH: {fmt_ts(total)} (the clean cut), {len(rows)} lines', '',
         f'THE START (the first {fmt_ts(START_S)}, at most {START_LINES} lines; clean time)']
    L += [row(r) for r in start]
    L += ['', f'LIVELY LINES IN BETWEEN (louder than usual, laughter, questions: cold-open candidates)']
    L += [row(r) for r in lively] or ['(none stood out)']
    L += ['', 'THE END (the last minute)']
    L += [row(r) for r in end]
    L += ['', 'WRITE: storyboard/choices.json (3 directions, 3 openings, one of them "as_recorded"; the storyboard '
          'skill has the format)']
    path = sb_dir(pdir) / 'choices-input.txt'
    path.write_text('\n'.join(L) + '\n', encoding='utf-8')
    if not quiet:
        print(f'-> {path}  ({len(start)} + {len(lively)} + {len(end)} lines)')
        print(f'next: Claude writes storyboard/choices.json, then  python run.py storyboard {pdir.name} --check')
    return path


def _line_info(pdir, timeline):
    """{line number: (first kept word, last kept word, clean start, clean end)} and the words."""
    words, rows = _rows(pdir, timeline)
    return words, {ln['n']: (ws[0], ws[-1], a, b) for ln, ws, a, b in rows}


def _num(line_id):
    try:
        return int(str(line_id).strip().lstrip('Ll'))
    except ValueError:
        return None


def check_opening(o, info, oid='opening'):
    """One opening's problems (the storyboard's choices and the plan before the edit, 1.3.0)."""
    problems = []
    kind = o.get('kind')
    if kind not in KINDS:
        problems.append(f"{oid}: kind must be one of {', '.join(KINDS)}")
        return problems
    if not str(o.get('what') or '').strip():
        problems.append(f'{oid}: "what" is missing (plain words for the owner)')
    if kind == 'start_at':
        n = _num(o.get('line'))
        if n not in info:
            problems.append(f"{oid}: line {o.get('line')} is not in the clean cut")
        elif info[n][2] > START_AT_MAX_S:
            problems.append(f"{oid}: opening at {o.get('line')} would cut the first {fmt_ts(info[n][2])} "
                            f"(at most {fmt_ts(START_AT_MAX_S)})")
    elif kind == 'cold_open':
        a, b = _num(o.get('from')), _num(o.get('to', o.get('from')))
        if a not in info or b not in info:
            problems.append(f"{oid}: lines {o.get('from')}-{o.get('to')} are not both in the clean cut")
            return problems
        if b < a:
            problems.append(f'{oid}: "to" comes before "from"')
            return problems
        t0, t1 = info[a][2], info[b][3]
        if t0 < COLD_OPEN_FROM_S:
            problems.append(f'{oid}: a cold open comes from later in the video (this starts at {fmt_ts(t0)})')
        if not COLD_OPEN_S[0] <= t1 - t0 <= COLD_OPEN_S[1]:
            problems.append(f'{oid}: the cold open is {t1 - t0:.1f} s; it should be '
                            f'{COLD_OPEN_S[0]:.0f}-{COLD_OPEN_S[1]:.0f} s')
    return problems


def check_choices(pdir, quiet=False):
    """-> (choices, problems)."""
    ch = load_json(sb_dir(pdir) / 'choices.json')
    if not ch:
        die(f'no storyboard/choices.json yet: python run.py storyboard {pdir.name} --choices (then Claude writes it)')
    timeline = load_json(pdir / 'timeline.json')
    words, info = _line_info(pdir, timeline)
    problems = []
    dirs, ops = ch.get('directions') or [], ch.get('openings') or []
    if len(dirs) != 3:
        problems.append(f'3 directions, please (there are {len(dirs)})')
    if len(ops) != 3:
        problems.append(f'3 openings, please (there are {len(ops)})')
    for x, pre in [(d, 'D') for d in dirs] + [(o, 'O') for o in ops]:
        if not str(x.get('id', '')).startswith(pre):
            problems.append(f"{x.get('id')!r}: ids are {pre}1, {pre}2, {pre}3")
    if len({d.get('id') for d in dirs} | {o.get('id') for o in ops}) != len(dirs) + len(ops):
        problems.append('an id is used twice')
    for d in dirs:
        for f in ('name', 'what'):
            if not str(d.get(f) or '').strip():
                problems.append(f"{d.get('id')}: \"{f}\" is missing")
        for f, allowed in FIELDS.items():
            if d.get(f) is not None and d[f] not in allowed:
                problems.append(f"{d.get('id')}: {f} must be one of {', '.join(allowed)}")
    if ops and not any(o.get('kind') == 'as_recorded' for o in ops):
        problems.append('one opening must be "as_recorded" (the way back)')
    for o in ops:
        problems += check_opening(o, info, o.get('id'))
    rec = ch.get('recommend') or {}
    if rec and (rec.get('direction') not in {d.get('id') for d in dirs} or rec.get('opening') not in {o.get('id') for o in ops}):
        problems.append('"recommend" names a direction or opening that is not listed')
    if not quiet:
        for p in problems:
            print(f'PROBLEM {p}')
        if not problems:
            print('-> the choices are fine. Ask the owner (one question each, your recommendation first), then:')
            print(f'   python run.py storyboard {pdir.name} --pick D? O?')
    return ch, problems


def set_opening(pdir, o, words, info):
    """cut.json "opening" from a checked opening (the pick, and the approved plan, 1.3.0)."""
    cut = load_json(pdir / 'cut.json', {}) or {}
    if o['kind'] == 'as_recorded':
        cut.pop('opening', None)
    elif o['kind'] == 'start_at':
        n = _num(o['line'])
        cut['opening'] = {'kind': 'start_at', 'line': f'L{n}', 'at': round(words[info[n][0]]['s'], 3), 'what': o['what']}
    else:
        a, b = _num(o['from']), _num(o.get('to', o['from']))
        cut['opening'] = {'kind': 'cold_open', 'from': f'L{a}', 'to': f'L{b}', 'what': o['what'],
                          'range': [round(words[info[a][0]]['s'], 3), round(words[info[b][1]]['e'], 3)]}
    save_json(pdir / 'cut.json', cut)


def pick(pdir, d_id, o_id):
    ch, problems = check_choices(pdir, quiet=True)
    if problems:
        die('the choices have problems: python run.py storyboard ' + pdir.name + ' --check')
    d = next((x for x in ch['directions'] if x['id'] == d_id), None)
    o = next((x for x in ch['openings'] if x['id'] == o_id), None)
    if not d or not o:
        die(f'no direction {d_id} or opening {o_id} in storyboard/choices.json')
    timeline = load_json(pdir / 'timeline.json')
    words, info = _line_info(pdir, timeline)
    project = load_json(pdir / 'project.json', {}) or {}
    project['direction'] = {**d, 'picked': datetime.date.today().isoformat()}
    save_json(pdir / 'project.json', project)
    set_opening(pdir, o, words, info)
    print(f"-> direction {d_id}: {d['name']}; opening {o_id}: {o['what']}")
    print(f'next: python run.py cut {pdir.name}   (the opening is part of the cut), then B-roll and polish as usual')


# ---------------------------------------------------------------- the beats

def sig(timeline):
    """What the storyboard shows: the polish fingerprint (cut, B-roll, zooms, text, sound) and the cold open."""
    from .polish import polish_sig
    extra = json.dumps({'co': timeline.get('cold_open'), 'mk': [(m.get('id'), m.get('frame')) for m in timeline['markers']
                                                               if m.get('by') == 'broll']}, sort_keys=True)
    return hashlib.md5((polish_sig(timeline) + extra).encode()).hexdigest()[:16]


def events(pdir, timeline):
    """[(clean seconds, text, ids)] of everything that changes on screen or in the sound."""
    fps = rate(timeline['fps'])

    def sec(f):
        return float(Fraction(f) / fps)
    out = []
    co = timeline.get('cold_open')
    op = (load_json(pdir / 'cut.json', {}) or {}).get('opening') or {}
    if co:
        out.append((0.0, f"Cold open: {co['lines'][0]}-{co['lines'][1]} ({fmt_ts(co['t0'])}) plays first, \"{co['say'][:90]}\"; "
                         'then the video from the start', ['cold_open']))
        out.append((0.0, 'The video from the start', ['opening']))
    elif op.get('kind') == 'start_at':
        out.append((0.0, f"Opens at {op.get('line')} (the warm-up before it is cut)", ['opening']))
    else:
        out.append((0.0, 'Opens as recorded', ['opening']))
    pol = load_json(pdir / 'polish.json', {}) or {}
    if pol.get('sections'):
        words, info = _line_info(pdir, timeline)
        for s in pol['sections']:
            n = _num(s.get('from'))
            if n in info:
                out.append((info[n][2], f"Part: {s.get('name') or ''}" + (f", music: {s['music']}" if s.get('music') else ''),
                            []))
    sfx_why = {x.get('id'): x.get('why') for x in pol.get('sfx') or []}
    for it in timeline['tracks'].get('V2') or []:
        where = ('as a band, your face visible' if (it.get('box') or {}).get('band') else
                 'in a box beside you' if it.get('layout') == 'side' else
                 f"small, {(it.get('box') or {}).get('corner', 'in a corner')}, your face visible"
                 if it.get('layout') == 'corner' else
                 'one more photo in the pile, until it covers the screen' if (it.get('box') or {}).get('pile') else
                 'one more photo in the wall, until it covers the screen' if (it.get('box') or {}).get('cover') else
                 'small, one more photo in the ring around your face' if it.get('layout') == 'ring' else 'full screen')
        out.append((sec(it['rec_f']), f"B-roll {it.get('label') or it.get('plan')} ({where}, {sec(it['len_f']):.1f} s)",
                    [it.get('plan')]))
    for z in timeline.get('zooms') or []:
        if z.get('kind') == 'jump':
            continue
        out.append((sec(z['f0']), f"Punch-in to {z['scale'] * 100:.0f} %" + (f" ({z['why']})" if z.get('why') else ''),
                    [f"Z{z['beat']}" if z.get('beat') is not None else 'zoom']))
    for it in timeline['tracks'].get('V3') or []:
        out.append((sec(it['rec_f']), f"Text {it.get('id')}: \"{it.get('text')}\"", [it.get('id')]))
    for it in timeline['tracks'].get('A3') or []:
        why = sfx_why.get(it.get('id'))
        out.append((sec(it['rec_f']), f"Sound {it.get('id')}: {it.get('mood')}" + (f" ({why})" if why else ''), [it.get('id')]))
    for m in timeline['markers']:
        if m.get('by') == 'broll' and m['color'] == 'purple':
            out.append((m['at'], f"Still needed {m.get('id')}: {m.get('what')} (a purple card in the preview; todo.md)",
                        [m.get('id')]))
        elif m.get('by') == 'broll' and m['color'] == 'blue':
            out.append((m['at'], f"GIF slot {m.get('id')}: {m.get('what')}", [m.get('id')]))
    for d in timeline.get('transitions') or []:
        out.append((d['t'], 'Dip to black (a new part)', []))
    if timeline.get('hold'):                            # 1.1.4: the last frame held while the end's sound plays
        out.append((float(timeline['duration']), f"The last frame held {timeline['hold']['len_f'] / float(rate(timeline['fps'])):.1f} s "
                    '(a freeze while the sound at the end plays)', ['hold']))
    if timeline.get('outro'):
        out.append((float(timeline['duration']), 'Your outro', ['outro']))
    return sorted(out, key=lambda e: e[0])


def beats(pdir, timeline):
    """Events within BEAT_JOIN_S joined: [{'n', 't', 'end', 'what': [...], 'ids': [...], 'words'}]."""
    words, rows = _rows(pdir, timeline)
    total = float(timeline['duration'])
    out = []
    co = timeline.get('cold_open')
    for t, text, ids in events(pdir, timeline):
        if out and t - out[-1]['t'] <= BEAT_JOIN_S and 'cold_open' not in out[-1]['ids']:
            out[-1]['what'].append(text)
            out[-1]['ids'] += [i for i in ids if i]
            continue
        out.append({'t': round(t, 3), 'what': [text], 'ids': [i for i in ids if i]})
        if 'cold_open' in ids:                          # its still and words: the cold open's own moment
            out[-1]['still_t'] = round(float(co['t0']) + min(0.6, (co['t1'] - co['t0']) / 2), 3)
    for k, b in enumerate(out):
        b['n'] = k + 1
        b['end'] = round(out[k + 1]['t'] if k + 1 < len(out) else total, 3)
        at = b.get('still_t', b['t'])
        r = next((r for r in rows if r[2] <= at + 0.3 <= r[3] + 0.3), None) or \
            next((r for r in rows if r[2] >= at), None)
        b['words'] = ' '.join(words[i]['w'] for i in r[1]) if r else ''
        b['line'] = f"L{r[0]['n']}" if r else None
    return out


# ---------------------------------------------------------------- the stills (Pillow: no render)

def _grab(path, t, w):
    """One frame of a video at t seconds, w pixels wide, as a Pillow image (or None)."""
    from io import BytesIO
    from PIL import Image
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t):.3f}', '-i', str(path), '-frames:v', '1',
                        '-vf', f'scale={w}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    return Image.open(BytesIO(r.stdout)).convert('RGB')


def _fit(img, W, H, blur_bg=True):
    """A picture filling W x H: fitted whole over a blurred, enlarged copy of itself (as the preview does)."""
    from PIL import Image, ImageFilter
    s_in = min(W / img.width, H / img.height)
    fg = img.resize((max(1, int(img.width * s_in)), max(1, int(img.height * s_in))))
    s_out = max(W / img.width, H / img.height)
    bg = img.resize((max(1, int(img.width * s_out) + 1), max(1, int(img.height * s_out) + 1)))
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    bg = bg.filter(ImageFilter.GaussianBlur(8)) if blur_bg else Image.new('RGB', (W, H))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return bg


def still(pdir, timeline, t, cache=None, base_only=False):
    """The planned picture at clean second t: the raw frame (zoomed if a punch-in covers it), the B-roll over it (full
    or in its box), a purple card where a picture is still missing, the text pop-ups and the logo. base_only: the
    (zoomed) frame of you alone (1.4.0: the critic finds your face under a pop-up)."""
    from PIL import Image, ImageDraw
    fps = rate(timeline['fps'])
    W0, H0 = int(timeline['width']), int(timeline['height'])
    W = STILL_W if W0 >= H0 else STILL_W * 9 // 16      # a vertical video: a narrower still of the same height
    H = int(round(W * H0 / W0 / 2)) * 2
    f = int(round(Fraction(t).limit_denominator(100000) * fps))
    cache = {} if cache is None else cache

    def covers(it):
        return it['rec_f'] <= f < it['rec_f'] + it['len_f']
    v1 = next((it for it in timeline['tracks']['V1'] if covers(it)), None)
    base = None
    if v1:
        if '_blur' not in cache:                        # 1.2.0: the background blurred in the stills too
            from .bgblur import attach
            cache['_blur'] = attach(pdir, timeline)
        from .bgblur import source_of
        m = timeline['media'][v1['media']]
        at = v1['src_in'] + (t - float(Fraction(v1['rec_f']) / fps))
        src, at = source_of(m, at)
        base = _grab(src, at, W)
    img = base.resize((W, H)) if base else Image.new('RGB', (W, H), (40, 40, 48))
    z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f < z['f1'] and z['scale'] > 1.0), None)
    if z:
        cw, ch = W / z['scale'], H / z['scale']
        x0 = min(max(0.0, z['cx'] * W - cw / 2), W - cw)
        y0 = min(max(0.0, z['cy'] * H - ch / 2), H - ch)
        img = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H))
    if base_only:
        return img
    for it in timeline['tracks'].get('V2') or []:
        if not covers(it):
            continue
        m = timeline['media'][it['media']]
        p = Path(m['path'])
        if m.get('kind') == 'still' or p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
            try:
                pic = Image.open(p).convert('RGB')
            except OSError:
                pic = None
        else:
            pic = _grab(p, it['src_in'] + (t - float(Fraction(it['rec_f']) / fps)), W)
        if pic is None:
            continue
        box = it.get('box') if it.get('layout') in ('side', 'corner', 'ring') else None
        if box and box.get('band'):                     # a vertical video's band (0.9.0)
            bh = max(2, int(H * box['h']))
            img.paste(_fit(pic, W, bh), (0, int(H * box['cy'] - bh / 2)))
        elif box:
            bw, bh = int(W * box.get('w', box['scale'])), int(H * box.get('h', box['scale']))
            small = _fit(pic, bw - 4, bh - 4)
            framed = Image.new('RGB', (bw, bh), (255, 255, 255))
            framed.paste(small, (2, 2))
            if box.get('angle'):                        # 2.1.0: a pile's photo, tilted
                framed = framed.convert('RGBA').rotate(float(box['angle']), resample=Image.BICUBIC, expand=True)
                img.paste(framed, (int(W * box['cx'] - framed.width / 2), int(H * box['cy'] - framed.height / 2)),
                          framed)
            else:
                img.paste(framed, (int(W * box['cx'] - bw / 2), int(H * box['cy'] - bh / 2)))
        else:
            img = _fit(pic, W, H)
    for mk in timeline['markers']:
        if mk.get('by') == 'broll' and mk['color'] in ('purple', 'blue') and \
                mk['frame'] <= f < mk['frame'] + int(float(mk.get('dur') or 2.0) * float(fps)):
            from . import textdraw                      # 1.0.0: Hindi letters joined on Windows too
            from .polish import font_for
            d = ImageDraw.Draw(img)
            if mk['color'] == 'purple':
                d.rectangle([0, 0, W, H], fill=(76, 29, 149))
                head = f"{mk.get('id')}: a picture is still needed"
                textdraw.text(img, (W // 2, H // 2 - 22), head, font_for(head, 22), (255, 255, 255), anchor='mm')
                words, rows, cur = str(mk.get('what') or '').split(), [], ''
                small = font_for(' '.join(words), 15)
                for w in words:
                    if cur and d.textlength(cur + ' ' + w, font=small) > W * 0.86:
                        rows.append(cur)
                        cur = w
                    else:
                        cur = (cur + ' ' + w).strip()
                rows.append(cur)
                for k, r in enumerate(rows[:3]):
                    textdraw.text(img, (W // 2, H // 2 + 8 + 20 * k), r, small, (225, 215, 255), anchor='mm')
            else:
                d.rectangle([W - W // 4, H // 20, W - W // 30, H // 20 + H // 6], fill=(30, 64, 175))
                d.text((W - W // 4 + 8, H // 20 + 8), f"{mk.get('id')} GIF", fill=(255, 255, 255),
                       font=font_for('GIF', 16))
    img = img.convert('RGBA')
    for tr in ('V3', 'V4'):
        for it in timeline['tracks'].get(tr) or []:
            if not covers(it):
                continue
            path = timeline['media'][it['media']]['path']
            if path not in cache:
                try:
                    cache[path] = Image.open(path).convert('RGBA').resize((W, H))
                except OSError:
                    cache[path] = None
            if cache[path] is not None:
                img.alpha_composite(cache[path])
    for it in (timeline['tracks'].get('V5') or []) + (timeline['tracks'].get('V6') or []):
        m = timeline['media'][it['media']]             # 1.1.3: an effect, 2.0.0: a graphic: its picture at this moment
        if covers(it) and m.get('kind') == 'still':    # (a long graphic's held picture)
            if m['path'] not in cache:
                try:
                    cache[m['path']] = Image.open(m['path']).convert('RGBA').resize((W, H))
                except OSError:
                    cache[m['path']] = None
            if cache[m['path']] is not None:
                img.alpha_composite(cache[m['path']])
        elif covers(it) and m.get('frames_pattern'):
            k = min(int(m['frames_last']), int(m['frames_first']) + f - it['rec_f'])
            try:
                img.alpha_composite(Image.open(m['frames_pattern'] % k).convert('RGBA').resize((W, H)))
            except OSError:
                pass
    return img.convert('RGB')


# ---------------------------------------------------------------- the page

def critic_list(pdir, bs):
    """[(beat, seconds, text)]: the critic's list for you (1.4.0), on this storyboard's beats."""
    from .critic import owner_list
    out = []
    for t, text in owner_list(pdir):
        b = [x for x in bs if x['t'] <= t + 1e-6 and 'still_t' not in x] or bs[:1]
        if b:
            out.append((b[-1]['n'], t, text))
    return out


def critic_score(pdir):
    """2.0.0: the critic's score for you in one line ("9.6 / 10 (the cut 10, ...)"), or None."""
    from .critic import owner_score
    s = owner_score(pdir)
    if not s:
        return None
    rounds = max(0, int(s.get('round') or 1) - 1)
    return s['line'] + (f" (under {s['min']:g} after {rounds} round{'s' if rounds != 1 else ''} of fixes: what needs "
                        'you is in the list below)' if s['under'] else '')


def write_page(pdir, timeline, bs, d):
    project = load_json(pdir / 'project.json', {}) or {}
    direction = project.get('direction') or {}
    co = timeline.get('cold_open')
    title = html.escape(project.get('title') or pdir.name)
    cards = []
    for b in bs:
        items = ''.join(f'<li>{html.escape(w)}</li>' for w in b['what'])
        cards.append(f'''<article id="b{b['n']}"><img src="stills/B{b['n']:03d}.jpg" alt="Beat {b['n']}" loading="lazy">
<div class="meta"><b>Beat {b['n']}</b> <span>{fmt_ts(b['t'])}{' · ' + html.escape(b['line']) if b.get('line') else ''}</span></div>
<p class="words">“{html.escape(b['words'][:220])}”</p><ul>{items}</ul></article>''')
    head = []
    if direction:
        head.append(f"<b>Direction:</b> {html.escape(direction.get('name', ''))}: {html.escape(direction.get('what', ''))}")
    if co:
        head.append(f"<b>Opening:</b> a cold open, {html.escape(co['lines'][0])}-{html.escape(co['lines'][1])}, then the video")
    from .firstboard import differences
    diff = differences(pdir, timeline)
    if diff:                                            # 2.1.0: what came out different from the first storyboard
        head.append('<div class="how"><b>Different from the first storyboard</b> (the one you said yes to):<ul>' + ''.join(
            f"<li>{'Place ' + str(n) + ': ' if n else ''}{html.escape(x)}</li>" for n, x in diff) + '</ul></div>')
    sc = critic_score(pdir)
    if sc:                                              # 2.0.0: the critic's score
        head.append(f'<b>The critic\'s score:</b> {html.escape(sc)}')
    unsure = critic_list(pdir, bs)
    if unsure:                                          # 1.4.0: what the critic left for you
        head.append('<div class="how"><b>I\'m not sure about these</b> (the critic looked before you; tell Claude what '
                    'to change, or nothing):<ul>' + ''.join(
                        f'<li><a href="#b{n}">Beat {n}</a> ({fmt_ts(t)}): {html.escape(x)}</li>' for n, t, x in unsure)
                    + '</ul></div>')
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard: {title}</title><style>
:root {{ --bg: #f6f5f2; --fg: #1d1d1f; --muted: #6b6b70; --card: #fff; --line: #e2e0da; --accent: #6d28d9; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #141416; --fg: #ececee; --muted: #a0a0a8; --card: #1e1e22; --line: #2e2e34; --accent: #a78bfa; }} }}
body {{ margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.45 system-ui, sans-serif; }}
header {{ padding: 20px 16px 8px; max-width: 1200px; margin: auto; }} h1 {{ margin: 0 0 6px; font-size: 22px; }}
header p {{ margin: 4px 0; color: var(--muted); }} .how {{ color: var(--fg); background: var(--card); border: 1px solid var(--line);
  border-radius: 10px; padding: 10px 12px; margin-top: 10px; }}
main {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; padding: 12px 16px 40px; max-width: 1200px; margin: auto; }}
article {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }}
article img {{ width: 100%; display: block; aspect-ratio: {int(timeline['width'])} / {int(timeline['height'])}; object-fit: cover; background: #000; }}
.meta {{ padding: 8px 12px 0; display: flex; justify-content: space-between; }} .meta b {{ color: var(--accent); }}
.meta span {{ color: var(--muted); font-variant-numeric: tabular-nums; }}
.words {{ margin: 6px 12px; font-style: italic; }} ul {{ margin: 0 0 12px; padding: 0 12px 0 30px; }}
</style></head><body><header><h1>Storyboard: {title}</h1>
<p>{len(bs)} beats · {fmt_ts(float(timeline['duration']))}{' + the cold open' if co else ''} · made {datetime.datetime.now():%d %b %Y, %H:%M}</p>
{''.join(h if h.startswith('<div') else f'<p>{h}</p>' for h in head)}
<p class="how">Nothing is rendered yet. Happy with it? Tell Claude <b>“approved”</b>. A change? Say it by beat number:
<b>“Beat 7: no zoom”</b>, <b>“Beat 12: another clip”</b>, <b>“Beat 3: text says …”</b>. Or <b>“just render it”</b>.</p>
</header><main>{''.join(cards)}</main></body></html>'''
    (d / 'storyboard.html').write_text(page, encoding='utf-8')


def build(pdir, quiet=False):
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    d = sb_dir(pdir)
    sd = d / 'stills'
    sd.mkdir(exist_ok=True)
    for old in sd.glob('B*.jpg'):
        old.unlink()
    bs = beats(pdir, timeline)
    if not quiet:
        print(f'-> {len(bs)} beats: drawing a still for each (no render) ...', flush=True)
    cache = {}
    for k, b in enumerate(bs, 1):
        span = b['end'] - b['t']
        t = b['still_t'] if 'still_t' in b else b['t'] + min(0.4, max(0.0, span / 2))
        if t >= float(timeline['duration']):
            t = max(0.0, float(timeline['duration']) - 0.1)
        still(pdir, timeline, t, cache).save(sd / f"B{b['n']:03d}.jpg", quality=82)
        if not quiet and k % 20 == 0:
            print(f'   {k}/{len(bs)}', flush=True)
    write_page(pdir, timeline, bs, d)
    s = sig(timeline)
    save_json(d / 'beats.json', {'sig': s, 'made': datetime.datetime.now().isoformat(timespec='seconds'), 'beats': bs})
    lines = [f"B{b['n']:03d} {fmt_ts(b['t'])} {'; '.join(b['what'])} | \"{b['words'][:100]}\"" for b in bs]
    from .firstboard import differences
    lines += [f"DIFFERENT from the first storyboard: {'Place ' + str(n) + ' ' if n else ''}{x}" for n, x in
              differences(pdir, timeline)]
    sc = critic_score(pdir)
    lines += [f'SCORE (the critic): {sc}'] if sc else []
    lines += [f"NOT SURE (the critic): Beat {n} {fmt_ts(t)} {x}" for n, t, x in critic_list(pdir, bs)]
    (d / 'storyboard.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    approved = load_json(d / 'approved.json', {}) or {}
    if approved.get('sig') != s:
        (d / 'approved.json').unlink(missing_ok=True)
    if not quiet:
        print(f"-> {d / 'storyboard.html'}  (open it in your browser)  and  storyboard.txt")
        print(f'next: the owner looks; "approved" ->  python run.py storyboard {pdir.name} --approve,  then export and '
              'resolve')
    return bs


# ---------------------------------------------------------------- approval and the render gate

def full_edit(timeline):
    """B-roll, finishing touches or a cold open: an edit worth a storyboard (a clean cut alone isn't)."""
    return bool(any(timeline['tracks'].get(k) for k in ('V2', 'V3', 'V4', 'V5', 'V6', 'A2', 'A3'))
                or any(z.get('kind') != 'jump' for z in timeline.get('zooms') or [])
                or timeline.get('cold_open') or any(m.get('by') == 'broll' for m in timeline['markers']))


def status(pdir, timeline):
    """'off' | 'not needed' | 'approved' | 'waiting' (made, not approved) | 'changed' (made for an older edit) | 'none'."""
    if not settings().get('storyboard', True):
        return 'off'
    if not full_edit(timeline):
        return 'not needed'
    d = Path(pdir) / 'storyboard'
    s = sig(timeline)
    if (load_json(d / 'approved.json', {}) or {}).get('sig') == s:
        return 'approved'
    made = load_json(d / 'beats.json', {}) or {}
    if not made:
        return 'none'
    return 'waiting' if made.get('sig') == s else 'changed'


def gate(pdir, timeline):
    """None when render (and, 0.11.0, the handoff to Resolve) may go on; otherwise what to do first."""
    st = status(pdir, timeline)
    name = Path(pdir).name
    back = ('(Or go on anyway: the same command with --anyway; settings.json "storyboard": false turns this step off.)')
    if st == 'none':
        return (f'This edit has B-roll or finishing touches: look at its storyboard before it goes to Resolve.\n'
                f'  python run.py storyboard {name}   then, after "approved":   python run.py storyboard {name} --approve\n' + back)
    if st == 'changed':
        return (f'The edit changed since its storyboard: python run.py storyboard {name} again, then --approve.\n' + back)
    if st == 'waiting':
        return (f'The storyboard waits for approval: output/{name}/storyboard/storyboard.html; then\n'
                f'  python run.py storyboard {name} --approve\n' + back)
    return None


def approve(pdir, note=''):
    timeline = load_json(pdir / 'timeline.json')
    st = status(pdir, timeline)
    if st in ('none', 'changed'):
        die(f'make the storyboard for this edit first: python run.py storyboard {pdir.name}')
    save_json(sb_dir(pdir) / 'approved.json', {'sig': sig(timeline), 'at': datetime.datetime.now().isoformat(timespec='seconds'),
                                               'note': note})
    print(f'-> approved. next: python run.py export {pdir.name}  then  python run.py resolve {pdir.name}  (render: only '
          'when the owner asks to save the video)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--choices', action='store_true', help='the input for 3 directions and 3 openings')
    g.add_argument('--check', action='store_true', help='check storyboard/choices.json')
    g.add_argument('--pick', nargs=2, metavar=('D', 'O'), help='the owner\'s choice, e.g. --pick D2 O3')
    g.add_argument('--approve', action='store_true', help='the owner approved the storyboard')
    g.add_argument('--status', action='store_true')
    ap.add_argument('--note', default='', help='--approve: what the owner said')
    ap.add_argument('--first', action='store_true',
                    help='2.1.0: the first storyboard (before any search); with --approve or --status: its yes')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.first:
        from . import firstboard
        if a.approve:
            firstboard.approve(pdir, a.note)
        elif a.status:
            print(firstboard.status(pdir))
        else:
            firstboard.build(pdir)
        return
    if a.choices:
        choices_input(pdir)
    elif a.check:
        _, problems = check_choices(pdir)
        raise SystemExit(1 if problems else 0)
    elif a.pick:
        pick(pdir, a.pick[0].upper(), a.pick[1].upper())
    elif a.approve:
        approve(pdir, a.note)
    elif a.status:
        timeline = load_json(pdir / 'timeline.json')
        print(status(pdir, timeline) if timeline else 'no timeline yet')
    else:
        build(pdir)


if __name__ == '__main__':
    main()
