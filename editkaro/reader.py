"""The reader (1.3.0): EditKaro looks at your own recording, line by line, before a full edit is planned.

    python run.py read <project>            the line pictures (read/sheet-NN.jpg) and the reader's input
    python run.py read <project> --check    joins the readers' parts, checks read/reader.json, prints its summary

Until 1.3.0 Claude read only your words and never saw you. Now every line you say gets a picture of you (your face
and hands, cropped from the frame) at its strongest moment, the loudest word, and a long line one more every few
seconds; a laugh in the sound gets its own picture, and a stretch of 20 s with no picture (you show something, you
don't talk) gets one too. Next to each line's words code writes the marks it can measure for free:

    [laughter 1.2 s]      the sound model heard laughing (sounds.json)
    [louder +5 dB]        louder than the lines around it (60 s either way); [quieter -7 dB] the other way
    [pause 0.9 s before]  a pause the viewer hears before the line
    [fast] / [slow]       words a second against this video's usual
    [looks away] / [no face]   from the line's picture
    [hands: heart 0.6 s] [fists at chest] [thumbs up] [hand on chest] [hand on face]
    [laughing face] [big smile] [surprised face]   1.6.0: your hands seen 10 times a second, your face 5
                          (gestures.py); each gesture also gets its own picture, at its peak (a pink label)

A reader helper (.claude/agents/editkaro-video-reader.md) reads the words, the marks and the sheets, and writes
read/reader.json: what the video is and its mood, a mark for each line that needs one (a joke's punchline, a scene
you describe, someone you introduce ...), the openings it would offer, the people and films with what each moment
needs, your gestures, and what it is unsure about. The main Claude turns it into the short plan you approve
(`brief`, the full-edit skill). Nothing here is sent anywhere: the pictures stay in output/<project>/read/.
"""
import argparse
import hashlib
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import die, film_of, fmt_ts, load_json, project_dir, save_json

# the pictures
TW, TH = 200, 250                 # one picture of you: portrait, face and hands
LABEL_H = 24
COLS, ROWS = 7, 3                 # 21 a sheet (about 1,550 Claude tokens, as ClipKaro's sheets)
GRAB_H = 720                      # frames are read at this height (a 4K frame is not needed to see a face)
CROP_UP, CROP_TALL, CROP_WIDE = 0.6, 4.2, 3.4   # the crop around a face, in face heights: above the face's top,
                                  # tall (down to the chest, where hands make a heart), wide
LONG_LINE_S = 7.0                 # a line longer than this gets a picture every CHUNK_S
CHUNK_S = 5.0
NET_S = 20.0                      # no picture for this long: one more (the clock as a safety net)
NEAR_S = 1.0                      # a laugh's picture is skipped when another picture is this close
HANDS_NEAR_S = 0.15               # a gesture's picture, unless another is this close (a heart lasts half a second)
WORKERS = 3                       # ffmpeg grabs at once (each a 4K decode: a few hundred MB)

# the marks code measures
LOUD_DB, QUIET_DB = 1.5, -2.0     # at least this far from the median of the lines within LOCAL_S ...
LOUD_TOP, QUIET_TOP = 0.10, 0.05  # ... and among this video's loudest 10 % / quietest 5 % (a clip-on mic and a phone
LOCAL_S = 60.0                    # keep lines within about 2 dB of each other: fixed numbers would never fire)
PAUSE_S = 0.7
FAST, SLOW = 1.3, 0.7             # words a second against the video's median (lines of 4+ words)
AWAY = 0.35                       # facecheck's "turned away"

# what the reader writes
MARKS = {
    'scene': 'describes a specific event, action, fight or film scene: that exact footage, for the whole line',
    'intro': 'introduces or names someone or something: a clip in the video\'s mood, the name on screen',
    'setup': 'sets up a joke: the face, nothing that gives the punchline away',
    'punchline': 'the joke lands here: the face stays; a punch-in; a sound or a picture after the beat, not on it',
    'sarcasm': 'a cheeky aside or sarcasm: the face, no clip on the line (one right after it at most)',
    'sincere': 'heartfelt or serious: the face, no clip, a calmer pace',
    'explanation': 'explains something that can be shown: a clip for the whole explanation, showing what is said',
    'list_item': 'an item of a list or ranking ("number 3: the war scene"): the number on screen (a rank graphic)',
    'shows': 'shows something to the camera (a phone, a poster): the face and the thing stay in the picture',
    'cta': 'asks to like, subscribe or comment: the face, with the subscribe / like button graphic',
    'fact': 'states a fact a page can prove: code shows that page there (a proof card, PR1 ...): no clip, no graphic, no pop-up',
}
NEEDS = ('scene', 'mood', 'picture')
PART_MIN = 15.0                   # a part for one reader: 15 minutes of the clean cut (and 20 s over the edge)
SUMMARY_LINES = 12


def read_dir(pdir):
    d = Path(pdir) / 'read'
    d.mkdir(exist_ok=True)
    return d


def _num(line_id):
    try:
        return int(str(line_id).strip().lstrip('Ll'))
    except ValueError:
        return None


# ---------------------------------------------------------------- the marks

def word_db(audio, sr, w):
    """A word's loudness in dB (the 16 kHz sound), or None when it is too short to measure."""
    import numpy as np
    x = audio[int(w['s'] * sr):int(w['e'] * sr)]
    if len(x) < sr // 20:
        return None
    return 20 * float(np.log10(float(np.sqrt(np.mean(x.astype('float64') ** 2))) + 1e-9))


def line_facts(words, rows, audio=None, sr=16000):
    """Per kept line: {'n', 'ws', 'a', 'b', 'db', 'wdb' ({word index: dB}), 'loudest' (word index), 'wps'}; rows as
    polish._lines gives them."""
    import numpy as np
    out = []
    for ln, ws, a, b in rows:
        wdb, db = {}, None
        if audio is not None:
            wdb = {k: d for k in ws if (d := word_db(audio, sr, words[k])) is not None}
            x = audio[int(words[ws[0]]['s'] * sr):int(words[ws[-1]]['e'] * sr)]
            if len(x) >= sr // 10:
                db = 20 * float(np.log10(float(np.sqrt(np.mean(x.astype('float64') ** 2))) + 1e-9))
        speak = max(0.3, words[ws[-1]]['e'] - words[ws[0]]['s'])
        out.append({'n': ln['n'], 'ws': ws, 'a': a, 'b': b, 'db': db, 'wdb': wdb, 'loudest': strongest(ws, wdb, words),
                    'wps': len(ws) / speak if len(ws) >= 4 else None})
    return out


def strongest(ws, wdb, words):
    """The loudest word of `ws` (its longest when loudness isn't known)."""
    known = [k for k in ws if k in wdb]
    if known:
        return max(known, key=lambda k: wdb[k])
    return max(ws, key=lambda k: words[k]['e'] - words[k]['s'])


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def marks(facts, words, sounds=None):
    """{line number: ['laughter 1.2 s', 'louder +5 dB', ...]}: what code can measure, next to the words."""
    sounds = sounds or {}
    laughs = sounds.get('laughter') or []
    music = sounds.get('music') or []
    wps_mid = _median([f['wps'] for f in facts if f['wps']])
    delta = {}
    for f in facts:
        near = [g['db'] for g in facts if g['db'] is not None and abs(g['a'] - f['a']) <= LOCAL_S]
        if f['db'] is not None and near:
            delta[f['n']] = f['db'] - _median(near)
    ds = sorted(delta.values())
    loud = max(LOUD_DB, ds[int(len(ds) * (1 - LOUD_TOP))] if ds else LOUD_DB)
    quiet = min(QUIET_DB, ds[int(len(ds) * QUIET_TOP)] if ds else QUIET_DB)
    out = {}
    for i, f in enumerate(facts):
        m = []
        s, e = words[f['ws'][0]]['s'], words[f['ws'][-1]]['e']
        nxt = words[facts[i + 1]['ws'][0]]['s'] if i + 1 < len(facts) else e + 3.0
        upto = min(max(nxt, e + 1.0), e + 3.0)          # a laugh just after the line belongs to it
        laugh = sum(max(0.0, min(ev[1], upto) - max(ev[0], s)) for ev in laughs)
        if laugh > 0.2:
            m.append(f'laughter {laugh:.1f} s')
        if any(ev[0] < e and ev[1] > s for ev in music):
            m.append('music')
        x = delta.get(f['n'])
        if x is not None and x >= loud:
            m.append(f'louder +{x:.1f} dB')
        elif x is not None and x <= quiet:
            m.append(f'quieter {x:.1f} dB')
        if i and f['a'] - facts[i - 1]['b'] >= PAUSE_S:
            m.append(f"pause {f['a'] - facts[i - 1]['b']:.1f} s before")
        if f['wps'] and wps_mid:
            if f['wps'] >= FAST * wps_mid:
                m.append('fast')
            elif f['wps'] <= SLOW * wps_mid:
                m.append('slow')
        if m:
            out[f['n']] = m
    return out


# ---------------------------------------------------------------- the pictures

def picture_times(facts, words, timeline_total, laughs=(), moments=()):
    """[(label, kind, raw second or None, clean second, line number)]: a picture at each line's loudest word, more
    in long lines, one at a laugh, one at the peak of each gesture code saw (1.6.0: moments with 'peak' and 'line'),
    and the clock where 20 s pass without one. Raw seconds are where the recording is read; a 'net' or 'hands'
    picture has only its clean second."""
    out = []
    for f in facts:
        ws = f['ws']
        dur = f['b'] - f['a']
        if dur <= LONG_LINE_S:
            groups = [ws]
        else:
            groups, cur, t0 = [], [], words[ws[0]]['s']
            for k in ws:
                if cur and words[k]['s'] - t0 >= CHUNK_S:
                    groups.append(cur)
                    cur, t0 = [], words[k]['s']
                cur.append(k)
            if cur:
                groups.append(cur)
        for g, grp in enumerate(groups):
            k = f['loudest'] if len(groups) == 1 else strongest(grp, f.get('wdb') or {}, words)
            raw = (words[k]['s'] + words[k]['e']) / 2
            clean = f['a'] + (raw - words[ws[0]]['s'])
            label = f"L{f['n']}" + ('' if g == 0 else 'bcdefghij'[min(g - 1, 8)])
            out.append((label, 'line', raw, clean, f['n']))
    for ev in laughs:
        mid = (ev[0] + ev[1]) / 2
        host = next((f for f in facts if words[f['ws'][0]]['s'] - 0.5 <= mid <= words[f['ws'][-1]]['e'] + 2.0), None)
        if not host:
            continue
        clean = host['a'] + (mid - words[host['ws'][0]]['s'])
        if any(abs(p[3] - clean) < NEAR_S for p in out):
            continue
        out.append((f"L{host['n']} laugh", 'laugh', mid, clean, host['n']))
    for m in moments:                                   # a gesture lasts a moment: its own picture, at its peak
        if m.get('line') is None or any(abs(p[3] - m['peak']) < HANDS_NEAR_S for p in out):
            continue
        out.append((f"L{m['line']} {m['kind']}", 'hands', None, m['peak'], m['line']))
    out.sort(key=lambda p: p[3])
    net, prev = [], 0.0
    for p in out + [(None, 'end', None, timeline_total, None)]:
        t = prev + NET_S
        while p[3] - t >= NET_S / 2:
            net.append((f'net {fmt_ts(t)}', 'net', None, t, None))
            t += NET_S
        prev = p[3]
    return sorted(out + net, key=lambda p: p[3])


def crop_box(face, w, h):
    """The crop (x0, y0, x1, y1) around a face row (x, y, fw, fh ...): from just above the head down to the chest,
    in the picture's portrait shape; the whole frame's middle when there is no face."""
    want = TW / TH
    if face is None:
        ch = h
        cw = min(w, ch * want)
        x0 = (w - cw) / 2
        return int(x0), 0, int(x0 + cw), int(ch)
    x, y, fw, fh = (float(v) for v in face[:4])
    ch = min(h, CROP_TALL * fh)
    cw = min(w, max(CROP_WIDE * fh, ch * want))
    ch = min(h, cw / want)
    cx = x + fw / 2
    x0 = min(max(0.0, cx - cw / 2), w - cw)
    y0 = min(max(0.0, y - CROP_UP * fh), h - ch)
    return int(x0), int(y0), int(x0 + cw), int(y0 + ch)


def where_raw(timeline, raw):
    """(media path, source second) of a raw recording second inside a kept piece, or None."""
    for it in timeline['tracks']['V1']:
        m = timeline['media'].get(it['media']) or {}
        a, b = it.get('rec_range') or (None, None)
        if m.get('kind') in (None, 'raw') and a is not None and a <= raw < b:
            return m['path'], it['src_in'] + (raw - a)
    return None


def where_clean(timeline, clean):
    """(media path, source second) of a clean (edit) second, or None."""
    from fractions import Fraction
    from .common import rate
    fps = rate(timeline['fps'])
    for it in timeline['tracks']['V1']:
        m = timeline['media'].get(it['media']) or {}
        t0 = float(Fraction(it['rec_f']) / fps)
        t1 = t0 + float(Fraction(it['len_f']) / fps)
        if m.get('kind') in (None, 'raw') and t0 <= clean < t1:
            return m['path'], it['src_in'] + (clean - t0)
    return None


def grab(path, at, out, lines=0):
    """One frame of a file at `at` seconds, GRAB_H high, into `out` (kept: a second run reuses it). lines: the video's
    height, when known (EK-016: a frame of a big recording is unpacked on the graphics card)."""
    from .card import one_picture
    for read, vf in [] if out.exists() else [*one_picture(path, lines), ([], '')]:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *read, '-ss', f'{max(0.0, at):.3f}', '-i', str(path),
                            '-frames:v', '1', '-vf', f'{vf}scale=-2:{GRAB_H}', '-q:v', '3', str(out)], capture_output=True)
        if r.returncode == 0 and out.exists():
            break
    return out


def game_tile(img, cam, W):
    """EK-028: a gaming video's picture: the whole game above, his webcam under it, larger. W: the recording's width."""
    import cv2
    import numpy as np
    from PIL import Image
    out = np.full((TH, TW, 3), 24, np.uint8)
    gh = round(TW * img.shape[0] / img.shape[1])
    out[:gh] = cv2.resize(img, (TW, gh), interpolation=cv2.INTER_AREA)
    if cam:
        k = img.shape[1] / W
        x, y, w, h = (int(cam[n] * k) for n in ('x', 'y', 'w', 'h'))
        s = min((TH - gh - 4) / h, TW / w)
        w1, h1 = int(w * s), int(h * s)
        x1 = (TW - w1) // 2
        out[gh + 4:gh + 4 + h1, x1:x1 + w1] = cv2.resize(img[y:y + h, x:x + w], (w1, h1), interpolation=cv2.INTER_CUBIC)
    return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))


def tile(frame_path, game=None):
    """(the picture of you, its face facts): the crop around the biggest face, or the frame's middle. game (EK-028): (the
    webcam's box or None, the recording's width): the game and your webcam; no face facts (you look at the game)."""
    import cv2
    import numpy as np
    from PIL import Image
    from . import facecheck, vision
    img = cv2.imread(str(frame_path))
    if img is None:
        return Image.new('RGB', (TW, TH), (40, 40, 44)), None
    if game:
        return game_tile(img, *game), None
    h, w = img.shape[:2]
    fs = vision.faces(img, min_h=0.05)
    face = fs[0][3] if fs else None
    facts = facecheck.measure(img) if fs else None
    x0, y0, x1, y1 = crop_box(face, w, h)
    crop = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2RGB)
    pic = Image.fromarray(np.ascontiguousarray(crop)).resize((TW, TH))
    return pic, facts


# ---------------------------------------------------------------- the input

def make(pdir, quiet=False):
    """The sheets and read/read-input.txt (or read/parts/read-part-NN.txt for a long video)."""
    from PIL import Image, ImageDraw
    from .broll import instruction_lines, references_line, spoken_instructions
    from .common import kind_line
    from .polish import _lines, font_for
    from .studio import rules_line
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    words, rows = _lines(pdir, timeline)
    if not rows:
        die('no kept lines in the clean cut')
    try:
        import soundfile as sf
        audio, sr = sf.read(str(pdir / 'audio16k.wav'), dtype='float32')
    except Exception:
        audio, sr = None, 16000
    facts = line_facts(words, rows, audio, sr)
    sounds = load_json(pdir / 'sounds.json', {}) or {}
    mk = marks(facts, words, sounds)
    total = float(timeline['duration'])
    from . import gestures                               # 1.6.0: your hands 10 times a second, your face 5
    seen = gestures.ensure(pdir, quiet=quiet)
    found = gestures.moments(seen) if seen else []
    for n, ms in gestures.marks_for(found, [(f['n'], f['a'], f['b']) for f in facts]).items():
        mk.setdefault(n, []).extend(ms)
    voice_only = bool(timeline.get('voice_only'))        # EK-032: only his voice: nothing to look at
    pics = [] if voice_only else picture_times(facts, words, total, sounds.get('laughter') or [],
                                               [m for m in found if m['kind'] not in gestures.FACES])
    d = read_dir(pdir)
    frames = d / 'frames'
    frames.mkdir(exist_ok=True)
    jobs = []
    for label, kind, raw, clean, n in pics:
        where = where_raw(timeline, raw) if raw is not None else where_clean(timeline, clean)
        if not where:
            continue
        path, at = where
        key = hashlib.md5(f'{path}|{at:.2f}'.encode()).hexdigest()[:12]
        jobs.append((label, kind, clean, n, path, at, frames / f'{key}.jpg'))
    if not quiet:
        print('-> only a voice: no pictures of you to look at' if voice_only else
              f'-> {len(jobs)} pictures of you ({len(rows)} lines) ...', flush=True)
    lines = {m['path']: int(m.get('height') or 0) for m in timeline['media'].values() if m.get('kind') == 'raw'}
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(lambda j: grab(j[4], j[5], j[6], lines.get(j[4], 0)), jobs))
    font = font_for('L100 0:00', 15)
    per = COLS * ROWS
    gaming = timeline.get('gaming')                      # EK-028
    sheets, on_sheet, face_of = [], {}, {}
    for old in d.glob('sheet-*.jpg'):
        old.unlink()
    for s0 in range(0, len(jobs), per):
        sheet = Image.new('RGB', (COLS * TW, ROWS * (TH + LABEL_H)), (16, 16, 20))
        dr = ImageDraw.Draw(sheet)
        for k, (label, kind, clean, n, path, at, fp) in enumerate(jobs[s0:s0 + per]):
            pic, ff = tile(fp, (gaming.get('webcam'), timeline['width']) if gaming else None)
            x, y = (k % COLS) * TW, (k // COLS) * (TH + LABEL_H)
            sheet.paste(pic, (x, y + LABEL_H))
            colour = {'line': (255, 230, 120), 'laugh': (140, 220, 255), 'hands': (255, 150, 210)}.get(kind, (170, 170, 170))
            dr.text((x + 4, y + 3), f'{label}  {fmt_ts(clean)}', fill=colour, font=font)
            name = f'sheet-{s0 // per + 1:02d}.jpg'
            on_sheet.setdefault(name, []).append(label)
            if kind == 'line' and n is not None and not gaming:
                if ff is None:
                    face_of.setdefault(n, 'no face')
                elif abs(ff['yaw']) > AWAY or ff['edge']:
                    face_of.setdefault(n, 'looks away' if abs(ff['yaw']) > AWAY else 'face at the edge')
        name = d / f'sheet-{s0 // per + 1:02d}.jpg'
        sheet.save(name, quality=82)
        sheets.append(name)
    for n, what in face_of.items():
        mk.setdefault(n, []).append(what)

    project = load_json(pdir / 'project.json', {}) or {}
    film = film_of(project)
    head = [kind_line(pdir), f'RULES: {rules_line(pdir)}',
            f"FILM: {film.get('title') or '(none set)'}{' (' + str(film['year']) + ')' if film.get('year') else ''}",
            f'LENGTH: {fmt_ts(total)} (the clean cut), {len(rows)} lines']
    wishes = project.get('wishes') or []
    if wishes:
        head.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{w}"' for w in wishes))
    if references_line(project):
        head.append(references_line(project))
    head += instruction_lines(spoken_instructions(pdir, timeline), ('show', 'note', 'zoom', 'text', 'sound', 'music'))
    from . import proof                                  # EK-025
    head += [proof.reader_line(pdir)] if proof.reader_line(pdir) else []
    from . import arrange                                # EK-021: he asked for his video by topic: the reader names them
    story = arrange.asked(pdir) and not arrange.arranged(pdir)
    from . import twoviews                               # EK-029
    head += twoviews.reader_lines(timeline)
    if gaming:
        from .gaming import reader_lines
        head += reader_lines(pdir, timeline)
    if voice_only:
        from .voiceonly import READER_LINE
        head.append(READER_LINE)
    from . import whenwhere                              # EK-032: a documentary: the dates and places he says
    head += [whenwhere.READER_LINE] if whenwhere.on(pdir) else []
    laughs = len(sounds.get('laughter') or [])
    head.append(f"SOUND: {laughs} laugh(s) heard" + ('' if sounds.get('model') else ' (no sound model: laughs not measured)')
                + f"; {len(sounds.get('music') or [])} stretch(es) of music")
    head.append('MARKS FROM CODE (hints, not answers): laughter, louder/quieter than the lines around, a pause before, '
                'fast/slow' + ('' if voice_only else ', looks away / no face (from the line\'s picture)')
                + ('; your hands seen 10 times a second, your face 5: ' + gestures.KINDS_LINE + ' (each gesture has its '
                   'own pink picture: check it there)' if seen else
                   '' if gestures.on(pdir) or voice_only else '; (face and hands not looked at: "gestures": false)'))

    def row(f):
        text = ' '.join(words[k]['w'] for k in f['ws'])
        m = mk.get(f['n'])
        return f"L{f['n']:<4} {fmt_ts(f['a'])}-{fmt_ts(f['b'])}" + (f"  [{'; '.join(m)}]" if m else '') + f'  "{text}"'

    out = d / 'read-input.txt'
    parts = d / 'parts'
    shutil.rmtree(parts, ignore_errors=True)
    sheet_list = 'SHEETS: none (only a voice)' if voice_only else 'SHEETS (output/' + pdir.name + '/read/; each picture is labelled with its line and clean time: yellow = the ' \
        'line\'s strongest moment, b/c = later in a long line, blue = a laugh, pink = a gesture code saw, grey = the clock, no line): ' + \
        '; '.join(f"{k}: {v[0]}..{v[-1]}" for k, v in on_sheet.items())
    if total <= PART_MIN * 60 * 1.3:
        body = head + ([arrange.ASK_LINE] if story else []) + [sheet_list, '', 'LINES (clean time)'] + [row(f) for f in facts]
        out.write_text('\n'.join(body) + '\nWRITE: output/' + pdir.name + '/read/reader.json\n', encoding='utf-8')
        n_parts = 1
    else:
        parts.mkdir()
        n_parts = int(-(-total // (PART_MIN * 60)))
        for k in range(n_parts):
            lo, hi = k * PART_MIN * 60 - 20, (k + 1) * PART_MIN * 60 + 20
            mine = [f for f in facts if lo <= f['a'] < hi]
            mine_sheets = '; '.join(f"{s}: {v[0]}..{v[-1]}" for s, v in on_sheet.items()
                                    if any(_num(x.split()[0].rstrip('bcdefghij')) in {f['n'] for f in mine}
                                           for x in v if x.startswith('L')))
            (parts / f'read-part-{k + 1:02d}.txt').write_text(
                '\n'.join(head + [f'PART {k + 1} of {n_parts}: {fmt_ts(max(0, lo))}-{fmt_ts(min(total, hi))} (20 s over each '
                                  'edge, for context: mark only your own lines)', 'SHEETS (output/' + pdir.name + '/read/): '
                                  + mine_sheets, '', 'LINES (clean time)'] + [row(f) for f in mine])
                + f'\nWRITE: output/{pdir.name}/read/parts/read-part-{k + 1:02d}.json\n', encoding='utf-8')
        out.write_text('\n'.join(head) + f'\n(long video: {n_parts} parts in read/parts/)\n', encoding='utf-8')
    save_json(d / 'marks.json', {'built': timeline.get('built'), 'marks': {str(k): v for k, v in mk.items()},
                                 'sheets': on_sheet, 'moments': found})
    if not quiet:
        print(f'-> {len(sheets)} sheet(s) in {d}/ (about {len(sheets) * 1.55:.0f}k tokens to read), '
              f'{sum(1 for f in facts if f["n"] in mk)} lines with marks')
        print(f'-> reader input: {out if n_parts == 1 else parts} ({n_parts} part(s))')
        print('next: one editkaro-video-reader helper per part (all at once), then  '
              f'python run.py read {pdir.name} --check')
        if story and n_parts > 1:
            print(f'      story order: the topics need the whole video at once: after that  python run.py arrange {pdir.name}')
    return n_parts


# ---------------------------------------------------------------- what the reader wrote

def merge_parts(pdir):
    """read/parts/read-part-NN.json -> read/reader.json (a line marked twice in the overlap: the first part's)."""
    parts = sorted((read_dir(pdir) / 'parts').glob('read-part-*.json'))
    if not parts:
        return load_json(read_dir(pdir) / 'reader.json')
    doc = {'version': 1, 'video': [], 'lines': [], 'hooks': [], 'subjects': [], 'gestures': [], 'unsure': [], 'notes': []}
    seen = set()
    by_name = {}
    for p in parts:
        d = load_json(p) or {}
        if d.get('video'):
            doc['video'].append(d['video'])
        for x in d.get('lines') or []:
            key = (x.get('line'), x['mark'] if x.get('mark') in ('fact', 'when') else '')      # (EK-025: a line may be a fact and
            #                                                                         something else too; EK-032: and have a date)
            if key not in seen:
                seen.add(key)
                doc['lines'].append(x)
        for s in d.get('subjects') or []:
            key = str(s.get('name', '')).lower()
            if key in by_name:
                by_name[key]['lines'] = list(dict.fromkeys((by_name[key].get('lines') or []) + (s.get('lines') or [])))
                by_name[key].setdefault('moments', []).extend(s.get('moments') or [])
            else:
                by_name[key] = dict(s)
                doc['subjects'].append(by_name[key])
        for k in ('hooks', 'gestures', 'unsure'):
            doc[k] += d.get(k) or []
        if d.get('notes'):
            doc['notes'].append(d['notes'])
    doc['notes'] = ' | '.join(doc['notes'])
    save_json(read_dir(pdir) / 'reader.json', doc)
    return doc


def check(pdir, quiet=False):
    """-> (reader.json, problems); prints the problems, or a short summary for the main Claude."""
    from .polish import _lines, shortened_lines
    from .storyboard import check_opening
    doc = merge_parts(pdir)
    if not doc:
        die(f'no read/reader.json yet: python run.py read {pdir.name}, then the reader helpers write it')
    timeline = load_json(pdir / 'timeline.json')
    words, rows = _lines(pdir, timeline)
    info = {ln['n']: (ws[0], ws[-1], a, b) for ln, ws, a, b in rows}
    problems, short = [], shortened_lines(pdir, timeline)

    def line_ok(x, what):
        n = _num(x)
        if n not in info:
            if n not in short:                              # (it is there, only shorter: nothing to mend)
                problems.append(f'{what}: line {x} is not in the clean cut')
            return False
        return True
    video = doc.get('video')
    videos = video if isinstance(video, list) else [video] if video else []
    if not videos or not any(str(v.get('mood') or '').strip() for v in videos if isinstance(v, dict)):
        problems.append('"video": what it is about and its mood are missing')
    for x in doc.get('lines') or []:
        if line_ok(x.get('line'), f"lines {x.get('line')}") and x.get('mark') not in MARKS and x.get('mark') != 'when':
            problems.append(f"{x.get('line')}: mark must be one of {', '.join(MARKS)}")
    for k, h in enumerate(doc.get('hooks') or [], 1):
        if not (line_ok(h.get('from'), f'hook {k}') and line_ok(h.get('to', h.get('from')), f'hook {k}')):
            continue
        problems += check_opening({'kind': 'cold_open', 'from': h.get('from'), 'to': h.get('to', h.get('from')),
                                   'what': h.get('why') or h.get('what') or ''}, info, f'hook {k}')
    for s in doc.get('subjects') or []:
        if not str(s.get('name') or '').strip():
            problems.append('a subject without a "name"')
        for m in s.get('moments') or []:
            line_ok(m.get('line'), f"{s.get('name')}")
            if m.get('need') not in NEEDS:
                problems.append(f"{s.get('name')} {m.get('line')}: need must be one of {', '.join(NEEDS)}")
    for g in doc.get('gestures') or []:
        line_ok(g.get('line'), 'gesture')
    from . import proof                                 # EK-025: the facts a page can prove
    problems += proof.problems_of(doc)
    from . import whenwhere                             # EK-032: a documentary's dates and places
    problems += whenwhere.problems_of(doc)
    for u in doc.get('unsure') or []:
        line_ok(u.get('line'), 'unsure')
        if not str(u.get('question') or '').strip():
            problems.append(f"unsure {u.get('line')}: the question is missing")
    if doc.get('topics'):
        from .arrange import check_topics, with_story
        problems += check_topics(with_story(doc['topics'], doc.get('story')), set(info) | short)
    if not quiet:
        for p in problems:
            print(f'PROBLEM {p}')
        if not problems:
            for v in videos:
                print(f"VIDEO: {v.get('about', '')} | mood: {v.get('mood')} | energy: {v.get('energy', '?')}")
            counts = {}
            for x in doc.get('lines') or []:
                counts[x['mark']] = counts.get(x['mark'], 0) + 1
            print(f"MARKS: {len(doc.get('lines') or [])} of {len(rows)} lines: "
                  + ', '.join(f'{k} {v}' for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))
            for h in (doc.get('hooks') or [])[:3]:
                print(f"HOOK {h.get('from')}-{h.get('to', h.get('from'))} ({fmt_ts(info[_num(h['from'])][2])}): {h.get('why', '')}")
            for s in (doc.get('subjects') or [])[:SUMMARY_LINES]:
                ms = s.get('moments') or []
                print(f"SUBJECT {s.get('name')}" + (f" ({s['actor']})" if s.get('actor') else '')
                      + f": {len(ms)} moment(s): " + ', '.join(f"{m.get('line')} {m.get('need')}" for m in ms[:6]))
            for g in doc.get('gestures') or []:
                print(f"GESTURE {g.get('line')}: {g.get('what')} -> {g.get('effect', '?')}")
            for row in proof.summary_lines(doc, pdir) + whenwhere.summary_lines(doc):
                print(row)
            for u in doc.get('unsure') or []:
                print(f"UNSURE {u.get('line')}: {u.get('question')}")
            from .arrange import arranged, asked
            if asked(pdir) and not arranged(pdir):
                print(f'STORY ORDER (he asked for it): first  python run.py arrange {pdir.name}  (the plan shows its list)')
            from .shorten import waiting
            if waiting(pdir):                            # EK-027
                print(f'A LENGTH (he asked for it): first  python run.py shorten {pdir.name}  (the plan shows its list)')
            print(f'-> fine. Next: write output/{pdir.name}/brief.json (the full-edit skill), then  '
                  f'python run.py brief {pdir.name} --check')
    return doc, problems


def line_marks(pdir):
    """{line number: (mark, note)}: the reader's marks, with the approved plan's changes over them (1.3.0)."""
    from . import proof
    doc = load_json(Path(pdir) / 'read' / 'reader.json', {}) or {}
    out = {}
    for x in doc.get('lines') or []:
        n = _num(x.get('line'))
        if x.get('mark') == 'fact' and (n in out or not proof.on(pdir)):      # (EK-025: a line's other mark is said first)
            continue
        if n is not None and x.get('mark') in MARKS:
            out[n] = (x['mark'], x.get('note') or x.get('claim') or '')
    brief = load_json(Path(pdir) / 'brief.json', {}) or {}
    for x in brief.get('marks') or []:
        n = _num(x.get('line'))
        if n is None:
            continue
        if x.get('mark') in MARKS:
            out[n] = (x['mark'], x.get('note') or x.get('claim') or '')
        elif x.get('mark') in (None, '', 'none', 'plain'):
            out.pop(n, None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help="join the readers' parts, check read/reader.json")
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.check:
        _, problems = check(pdir)
        raise SystemExit(1 if problems else 0)
    make(pdir)


if __name__ == '__main__':
    main()
