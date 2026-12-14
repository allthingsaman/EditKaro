"""A reference clip with notes (2.0.0): one moment of someone else's video you point at, "this video, 0:45-1:20:
copy its motion graphics". The style card measures whole channels; this is one stretch, and what to copy from it.

    python run.py refclip <project> <link> --from 0:45 --to 1:20 --notes "copy its motion graphics"
    python run.py refclip <project> <file> --from 0:45 --to 1:20 --notes "..."
                                              a video on this computer: code measures it and Claude looks at its
                                              pictures; it is never sent to Gemini (it may be yours)
    python run.py refclip <project>                  this video's reference clips and their notes
    python run.py refclip <project> --again R1       Gemini watches it again (it was busy, or a key was added)
    python run.py refclip <project> --check R1       after Claude wrote refclip/R1/claude.json (no Gemini)
    python run.py refclip <project> --drop R1        forget one
    --mine: it is your own video (never sent); --no-gemini: code and Claude only, this time

What happens. Only that stretch is downloaded (up to 720p) into output/<project>/refclip/R1/clip.mp4. Code measures it:
the cuts (how many a minute, the shortest), zooms and moves, its colours (and a readable set of four for the pop-ups:
`python run.py colours <project> --pick reference`), how loud it is, the music and the sound effects with their
seconds, and draws a sheet of pictures. Then Gemini watches the stretch (the small file through the Files API, deleted
from Google's side right after; up to 4 pictures a second, so quick graphics are seen; Google's default is 1) and
writes what to copy, led by your notes: the graphics (in EditKaro's own kinds where one fits), colours, the look of the
words, the sounds and when they fall, the music, the pace, where the speaker and the pictures sit, the transitions,
and what EditKaro can't make. Why a file and not the link: with a YouTube link Gemini still takes all of its sound
(a reported bug, August 2026), and code needs the file anyway.

Where the notes go: the plan you approve says what it copies (brief.json "reference"); the B-roll planner and polish
get them as REFERENCE lines, before the style card's amounts (your pick for this video wins over the channels' average).

Never your own videos: a file on this computer, a link from your channel (settings "my_channels": your channel links or
@handles) or one you call yours (--mine) is never sent. Off: no reference given, nothing changes; "gemini": false in
settings or the project: code and Claude only.
"""
import argparse
import datetime
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

from .common import die, fmt_ts, load_json, project_dir, save_json, settings

FOLDER = 'refclip'
FRAMES_MAX = 160          # pictures Gemini looks at, at most (about 41,000 tokens at the default detail)
FPS_MIN, FPS_MAX = 0.5, 4.0
LONG_S = 300              # longer than this is not "one moment": warned about, still done
HEIGHT = 720
SHEET_COLS, SHEET_ROWS, TILE_W = 8, 5, 240
SHEET_STEP_MIN = 0.5
EFFECT_ON = 0.15          # YAMNet's score for a whoosh, hit, ding or "sound effect" at least this: one is heard
MOVE_ZOOM = 0.03          # a shot growing or shrinking at least 3 % is a zoom
MOVE_PAN = 0.03           # ... moving at least 3 % of the picture a second is a pan
COPY_MAX = 8
LIMIT = 220               # letters of one note


def root(pdir):
    return Path(pdir) / FOLDER


def fps_for(length):
    """Pictures a second for Gemini: up to FPS_MAX on a short stretch, fewer on a long one (FRAMES_MAX at most)."""
    return round(min(FPS_MAX, max(FPS_MIN, FRAMES_MAX / max(1.0, float(length)))), 2)


def refs(pdir):
    """This video's reference clips: [notes.json dicts], R1 first."""
    out = []
    d = root(pdir)
    if d.is_dir():
        for f in d.glob('R*/notes.json'):
            n = load_json(f)
            if n and n.get('id'):
                out.append(n)
    return sorted(out, key=lambda n: int(re.sub(r'\D', '', n['id']) or 0))


def next_id(pdir):
    have = {n['id'] for n in refs(pdir)}
    return next(f'R{i}' for i in range(1, len(have) + 2) if f'R{i}' not in have)


def described(pdir, n):
    """What to copy, as written: Claude's own look (claude.json) when Gemini did not watch it, else Gemini's answer.
    -> (answer dict or None, 'gemini' | 'claude' | None)."""
    mine = load_json(root(pdir) / n['id'] / 'claude.json')
    if mine:
        return clean(mine), 'claude'
    g = (n.get('gemini') or {}).get('answer')
    return (clean(g), 'gemini') if g else (None, None)


# ---------------------------------------------------------------- where it comes from

def source_of(src):
    """('file', Path) | ('youtube', link) | ('x', link) | ('video', link). A picture or a GIF page is refused."""
    p = Path(str(src)).expanduser()
    if p.is_file():
        return 'file', p.resolve()
    from .assets import link_kind
    kind, val = link_kind(src)
    if kind in ('picture', 'giphy'):
        die('a reference clip is a video (a picture or a GIF has no motion or sound to copy): give the video\'s link')
    if not re.match(r'^https?://', str(src).strip()):
        die(f'not a file on this computer, and not a link: {src}')
    if kind == 'youtube':
        return 'youtube', f'https://www.youtube.com/watch?v={val}'
    return kind, str(src).strip()


def link_info(url):
    """{'title', 'channel', 'channel_id', 'handle', 'channel_url', 'duration'} of a video page (yt-dlp, no download)."""
    from .youtube import run
    r = run('--skip-download', '--no-playlist', '--print',
            '%(title)s\t%(channel)s\t%(channel_id)s\t%(uploader_id)s\t%(channel_url)s\t%(duration)s', url, timeout=180)
    line = (r.stdout or '').strip().splitlines()
    if r.returncode != 0 or not line:
        die('could not read that link:\n' + '\n'.join((r.stderr or '').strip().splitlines()[-3:]))
    vals = [('' if v in ('NA', 'None') else v) for v in (line[0].split('\t') + [''] * 6)[:6]]
    out = dict(zip(('title', 'channel', 'channel_id', 'handle', 'channel_url', 'duration'), vals))
    try:
        out['duration'] = float(out['duration'])
    except ValueError:
        out['duration'] = None
    return out


def is_mine(info, mine=None):
    """True when the link's channel is one of yours (settings "my_channels": links, @handles or channel ids)."""
    mine = settings().get('my_channels') if mine is None else mine
    if isinstance(mine, str):
        mine = [mine]
    have = {str(info.get(k) or '').strip().rstrip('/').lower() for k in ('channel_id', 'handle', 'channel_url')} - {''}
    have |= {h.rsplit('/', 1)[-1] for h in have}
    for m in mine or []:
        m = str(m).strip().rstrip('/').lower()
        if m and (m in have or m.rsplit('/', 1)[-1] in have or '@' + m.lstrip('@') in have):
            return True
    return False


def _h264(got, out):
    from .assets import _codec
    if _codec(got) != 'h264':                                    # OpenCV can't read every codec (AV1)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(got), '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '20', '-c:a', 'aac', str(out)], check=True)
        got.unlink(missing_ok=True)
    elif got != out:
        got.replace(out)


def fetch(url, a, b, out):
    """Only the stretch a-b of a video page, up to 720p -> out (mp4), or die."""
    from .youtube import run
    tmp = out.parent / 'dl'
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    h = HEIGHT
    r = run('-f', f'bv*[height<={h}][vcodec^=avc1]+ba[ext=m4a]/b[height<={h}][vcodec^=avc1]/bv*[height<={h}]+ba/b[height<={h}]/b',
            '--no-playlist', '--download-sections', f'*{a:.2f}-{b:.2f}', '--force-keyframes-at-cuts',
            '--merge-output-format', 'mp4', '-o', str(tmp / 'v.%(ext)s'), url, timeout=900)
    got = sorted(tmp.glob('v.*'))
    if r.returncode != 0 or not got:
        shutil.rmtree(tmp, ignore_errors=True)
        die('could not download that stretch:\n' + '\n'.join((r.stderr or '').strip().splitlines()[-3:]))
    _h264(got[0], out)
    shutil.rmtree(tmp, ignore_errors=True)


def cut_file(path, a, b, out):
    """The stretch a-b of a file on this computer, up to 720p -> out (mp4)."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-i', str(path), '-t', f'{b - a:.3f}',
                        '-vf', f"scale=-2:'min({HEIGHT},ih)'", '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                        '-c:a', 'aac', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0 or not out.exists():
        die('could not cut that stretch:\n' + '\n'.join((r.stderr or '').strip().splitlines()[-3:]))


# ---------------------------------------------------------------- what code measures

def frames_every(clip, step):
    """[(t, BGR picture)] every `step` seconds of a video file."""
    import cv2
    from .common import open_video
    cap = open_video(clip)
    out, t = [], step / 2
    dur = (cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / (cap.get(cv2.CAP_PROP_FPS) or 25)
    while t < max(dur, step):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, img = cap.read()
        if not ok:
            break
        out.append((round(t, 2), img))
        t += step
    cap.release()
    return out


def colours_of(frames):
    """(the stretch's main colours [{hex, share}], a readable set of four for the pop-ups or None)."""
    import cv2
    from .colours import all_clusters, make, to_hex
    px = []
    for _, img in frames:
        h, w = img.shape[:2]
        small = cv2.resize(img, (160, max(1, int(160 * h / w))), interpolation=cv2.INTER_AREA)
        px.append(cv2.cvtColor(small, cv2.COLOR_BGR2RGB).reshape(-1, 3))
    if not px:
        return [], None
    cs = all_clusters(np.concatenate(px))
    main = [{'hex': to_hex(rgb), 'share': round(share, 3)} for share, rgb in sorted(cs, key=lambda c: -c[0])[:8]]
    return main, make(cs)


def sounds_of(clip, dur):
    """{'loudness_lufs', 'music_share', 'speech_share', 'effects': [{'at', 'kind'}]} heard by YAMNet on the mix (an
    effect under a voice can be missed), or {} without the sound model."""
    import tempfile
    from .final import loudness
    from .sound import YAMNET_WIN, class_scores
    from .style import EFFECTS, MUSIC_ON, SOUND_KINDS
    out = {'loudness_lufs': loudness(clip)[0]}
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / 'a.wav'
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(clip), '-vn', '-ac', '1', '-ar', '16000', str(wav)],
                           capture_output=True)
        if r.returncode != 0 or not wav.exists():
            return out
        times, sc = class_scores(wav, SOUND_KINDS)
    if times is None or not len(times):
        return out
    out['music_share'] = round(float((sc['music'] >= MUSIC_ON).mean()), 2)
    out['speech_share'] = round(float((sc['speech'] >= 0.3).mean()), 2)
    best = np.max(np.vstack([sc[k] for k in EFFECTS]), axis=0)
    effects, k = [], 0
    while k < len(times):
        if best[k] >= EFFECT_ON:
            j = k
            while j + 1 < len(times) and best[j + 1] >= EFFECT_ON:
                j += 1
            top = k + int(np.argmax(best[k:j + 1]))
            kind = max(EFFECTS, key=lambda e: float(sc[e][top]))
            at = round(min(dur, float(times[top]) + YAMNET_WIN / 2), 2)
            effects.append({'at': at, 'kind': kind})
            k = j + 1
        else:
            k += 1
    out['effects'] = effects
    return out


def measure(clip):
    """What code measures in the stretch (seconds from its start)."""
    from . import shots as shotlib
    from .common import probe
    dur = float(probe(str(clip))['duration'])
    found, _ = shotlib.detect(clip)
    found = [s for s in found if s[1] - s[0] > 0.01] or [(0.0, dur)]
    lens = [b - a for a, b in found]
    moves = []
    for i, first, _mid, last in shotlib.shot_frames(clip, found, width=640):
        a, b = found[i]
        mo = shotlib.motion(first, last, max(0.05, b - a - 2 * shotlib.EDGE))
        if not mo.get('ok'):
            continue
        if abs(mo['scale'] - 1) >= MOVE_ZOOM:
            moves.append({'at': round(a, 2), 'what': 'zoom in' if mo['scale'] > 1 else 'zoom out',
                          'by': round(abs(mo['scale'] - 1), 3), 'shot_s': round(b - a, 2)})
        elif max(abs(x) for x in mo['pan']) >= MOVE_PAN:
            moves.append({'at': round(a, 2), 'what': 'pan', 'shot_s': round(b - a, 2)})
    main, readable = colours_of(frames_every(clip, 0.5))
    return {'duration': round(dur, 2), 'cuts': len(found) - 1,
            'cuts_per_min': round((len(found) - 1) / max(dur, 1) * 60, 1),
            'shot_s': {'shortest': round(min(lens), 2), 'average': round(sum(lens) / len(lens), 2)},
            'cuts_at': [round(a, 2) for a, _ in found[1:]], 'moves': moves,
            'colours': main, 'readable': readable, 'sound': sounds_of(clip, dur)}


def sheets(clip, out_dir, start=0.0):
    """Pictures of the stretch (one every half second or more, 40 a sheet), each labelled with its second in the
    stretch and in the source -> [file names]."""
    import cv2
    from .broll import _label
    from .common import imwrite, probe
    dur = float(probe(str(clip))['duration'])
    frames = frames_every(clip, max(SHEET_STEP_MIN, dur / (SHEET_COLS * SHEET_ROWS)))
    if not frames:
        return []
    h, w = frames[0][1].shape[:2]
    tw, th = (TILE_W, max(1, int(TILE_W * h / w))) if w >= h else (int(TILE_W * 0.6), max(1, int(TILE_W * 0.6 * h / w)))
    per, names = SHEET_COLS * SHEET_ROWS, []
    for k in range(0, len(frames), per):
        cells = [_label(cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA), f'+{t:.1f}  ({fmt_ts(start + t)})')
                 for t, img in frames[k:k + per]]
        while len(cells) % SHEET_COLS:
            cells.append(np.zeros_like(cells[0]))
        grid = np.vstack([np.hstack(cells[j:j + SHEET_COLS]) for j in range(0, len(cells), SHEET_COLS)])
        name = f'sheet-{k // per + 1}.jpg'
        imwrite(out_dir / name, grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
        names.append(name)
    return names


# ---------------------------------------------------------------- what Gemini (or Claude) writes

def kinds():
    from .graphics import KINDS
    return list(KINDS) + ['other']


def schema():
    hexes = {'type': 'array', 'items': {'type': 'string'}}
    timed = lambda *more: {'type': 'object', 'properties': {'at': {'type': 'number'}, 'what': {'type': 'string'},
                                                           **{m: {'type': 'string'} for m in more}},
                           'required': ['at', 'what']}
    graphic = timed('motion', 'sound', 'where')
    graphic['properties'].update({'kind': {'type': 'string', 'enum': kinds()}, 'colours': hexes})
    graphic['required'] = ['at', 'what', 'kind']
    return {'type': 'object', 'properties': {
        'summary': {'type': 'string'},
        'copy': {'type': 'array', 'items': {'type': 'string'}},
        'graphics': {'type': 'array', 'items': graphic},
        'text_style': {'type': 'object', 'properties': {k: {'type': 'string'} for k in
                                                        ('look', 'case', 'where', 'how_it_appears')} | {'colours': hexes}},
        'colours': {'type': 'object', 'properties': {r: {'type': 'string'} for r in ('background', 'text', 'accent', 'accent2')}},
        'sounds': {'type': 'array', 'items': timed('with')},
        'music': {'type': 'string'},
        'pace': {'type': 'object', 'properties': {k: {'type': 'string'} for k in ('cuts', 'zooms', 'feel')}},
        'layout': {'type': 'string'},
        'transitions': {'type': 'array', 'items': {'type': 'string'}},
        'cannot': {'type': 'array', 'items': {'type': 'string'}}},
        'required': ['summary', 'copy']}


def prompt(title, a, b, asked, measured):
    from .graphics import KINDS
    kinds_txt = '; '.join(f"{k}: {K['what']}" for k, K in KINDS.items())
    m = measured or {}
    return (f'This clip is {fmt_ts(a)}-{fmt_ts(b)} of the video "{title or "(no title)"}" ({m.get("duration", b - a):.0f} '
            f'seconds). A creator who makes talking-head videos in Hindi and Hinglish picked this moment to copy from. '
            f'He said: "{asked or "copy how it is edited"}". Watch and listen to all of it, then write, for the editor '
            'who will copy it into his video, in short simple English:\n'
            '- summary: what this stretch does, in one or two sentences.\n'
            f'- copy: at most {COPY_MAX} concrete things to copy, what he asked about first and most fully '
            '(e.g. "each title slides in from the left on a yellow bar, with a whoosh, 0.3 s before the word").\n'
            '- graphics: every graphic, text pop-up, sticker, arrow or animated element, with its second in this clip '
            '(from 0), what it shows, its kind (the nearest of these, else "other": ' + kinds_txt + '), its colours '
            '(#RRGGBB), how it moves in and out, where it sits on screen, and the sound with it.\n'
            '- text_style: how the words on screen look (font look, upper or lower case, colours, where, how they appear).\n'
            '- colours: the four colours a pop-up would need to look like this: background (the box behind words), text, '
            'accent (the colour that pops), accent2 (a second highlight), as #RRGGBB.\n'
            '- sounds: every sound effect with its second, what it is (whoosh, pop, ding, riser, bass hit, record '
            'scratch ...) and what it goes with.\n'
            '- music: the music, how loud under the voice, where it changes or stops.\n'
            '- pace: how often the picture changes (cuts), the zooms (punch-ins, slow zooms), and how it feels.\n'
            '- layout: where the speaker is, and where pictures and clips sit (full screen, beside him, a corner).\n'
            '- transitions: the transitions between shots, if any.\n'
            '- cannot: what a simple editor could not copy (3D, hand-drawn animation, the channel\'s own logo).\n'
            'Write only what you see and hear in this clip. Times are seconds from the start of this clip.')


def clean(ans):
    """Gemini's (or Claude's) answer, tidied: known keys only, notes cut to LIMIT letters, colours as #RRGGBB (a code
    without its # mended, anything else left out), a graphic kind EditKaro doesn't have -> other, times as numbers."""
    from .colours import to_hex, to_rgb
    if not isinstance(ans, dict):
        return None
    cut = lambda s: str(s or '').strip()[:LIMIT]
    code = lambda x: to_hex(to_rgb(x)) if isinstance(x, str) and to_rgb(x) else None   # Gemini drops the # (14 Dec)
    hexes = lambda xs: [code(x) for x in xs or [] if code(x)][:6]

    def num(x):
        try:
            return round(float(x), 2)
        except (TypeError, ValueError):
            return None
    out = {'summary': cut(ans.get('summary')), 'copy': [cut(c) for c in ans.get('copy') or [] if cut(c)][:COPY_MAX]}
    gs = []
    for g in ans.get('graphics') or []:
        if isinstance(g, dict) and cut(g.get('what')):
            gs.append({'at': num(g.get('at')), 'what': cut(g.get('what')),
                       'kind': g.get('kind') if g.get('kind') in kinds() else 'other', 'colours': hexes(g.get('colours')),
                       **{k: cut(g.get(k)) for k in ('motion', 'sound', 'where') if cut(g.get(k))}})
    out['graphics'] = gs[:20]
    ts = ans.get('text_style') if isinstance(ans.get('text_style'), dict) else {}
    out['text_style'] = {**{k: cut(ts.get(k)) for k in ('look', 'case', 'where', 'how_it_appears') if cut(ts.get(k))},
                         **({'colours': hexes(ts.get('colours'))} if hexes(ts.get('colours')) else {})}
    cs = ans.get('colours') if isinstance(ans.get('colours'), dict) else {}
    out['colours'] = {r: code(cs.get(r)) for r in ('background', 'text', 'accent', 'accent2') if code(cs.get(r))}
    out['sounds'] = [{'at': num(s.get('at')), 'what': cut(s.get('what')), **({'with': cut(s['with'])} if s.get('with') else {})}
                     for s in ans.get('sounds') or [] if isinstance(s, dict) and cut(s.get('what'))][:30]
    pace = ans.get('pace') if isinstance(ans.get('pace'), dict) else {}
    out['pace'] = {k: cut(pace.get(k)) for k in ('cuts', 'zooms', 'feel') if cut(pace.get(k))}
    for k in ('music', 'layout'):
        out[k] = cut(ans.get(k))
    for k in ('transitions', 'cannot'):
        out[k] = [cut(x) for x in ans.get(k) or [] if cut(x)][:8]
    return out


def watch(clip, title, a, b, asked, measured, fps):
    """Gemini watches the stretch's file (sent, then deleted from Google's side) -> (answer, model). Raises GeminiError."""
    from . import gemini
    info = {}
    text = prompt(title, a, b, asked, measured)

    def once(k, m):
        f = gemini.upload(clip, k=k)
        try:
            return gemini.ask({'uri': f['uri'], 'mime_type': f['mime_type']}, text, schema(), k=k, m=m, fps=fps)
        finally:
            gemini.forget(f['name'], k=k)
    ans = gemini.with_keys(once, info=info)
    if not clean(ans) or not clean(ans)['copy']:
        raise gemini.GeminiError('the answer had nothing to copy')
    return ans, info.get('model')


def may_send(pdir, n, no_gemini=False):
    """(True, '') when Gemini may watch this reference; else (False, why, in plain words)."""
    from . import gemini
    if n.get('mine'):
        return False, 'your own video: never sent'
    if n['source']['kind'] == 'file':
        return False, 'a file on this computer: never sent (it may be yours)'
    if no_gemini:
        return False, 'Gemini not asked this time (--no-gemini)'
    if not gemini.on(pdir):
        return False, 'Gemini is off ("gemini": false) or has no key'
    return True, ''


def ask_gemini(pdir, n, no_gemini=False):
    """Gemini's answer into notes n (or why not)."""
    from .gemini import GeminiError
    ok, why = may_send(pdir, n, no_gemini)
    if not ok:
        n['gemini'], n['not_sent'] = None, why
        return n
    clip = root(pdir) / n['id'] / 'clip.mp4'
    fps = fps_for(n['measured']['duration'])
    print(f"   Gemini watches it ({fps:g} pictures a second) ...", flush=True)
    try:
        ans, model = watch(clip, n['source'].get('title'), n['from'], n['to'], n.get('asked'), n['measured'], fps)
        n['gemini'], n['not_sent'] = {'model': model, 'fps': fps, 'answer': ans}, None
    except GeminiError as e:
        n['gemini'], n['not_sent'] = None, f'Gemini could not watch it: {e}'
    return n


# ---------------------------------------------------------------- the lines for the plan, the planners, the colours

def palette(pdir, rid=None):
    """A readable set of four for the pop-ups from a reference ({role: hex}, where from) or (None, why): what it
    showed when every colour is there and readable, else the readable set code drew from its colours."""
    from .colours import check
    rs = [n for n in refs(pdir) if rid in (None, n['id'])]
    for n in rs:
        d, _ = described(pdir, n)
        cs = (d or {}).get('colours') or {}
        if len(cs) == 4 and not check(cs):
            return cs, f"{n['id']}: the colours it showed"
        if n['measured'].get('readable'):
            return dict(n['measured']['readable']), f"{n['id']}: a readable set drawn from its colours"
    return None, 'no reference clip with colours' + (f' ({rid})' if rid else '') + ' for this video'


def sound_txt(m):
    """What code heard, and what it can't: on the mix, quiet music and soft effects under a voice are missed (the
    first real reference, 14 Dec: Gemini heard pops and a soft beat code did not), so Gemini's sounds come first."""
    snd = m.get('sound') or {}
    if snd.get('effects') is None:
        return 'sound not measured'
    return (f"code heard music {round(snd.get('music_share', 0) * 100)} % of the time and {len(snd['effects'])} sound "
            f"effect(s) (on the mix: quiet music and soft effects under a voice are missed)")


def _src(n):
    s = n['source']
    name = s.get('title') or Path(s.get('file') or '').name or s.get('link')
    return f"\"{name}\" {fmt_ts(n['from'])}-{fmt_ts(n['to'])}"


def lines(pdir, who='polish'):
    """The REFERENCE lines for a planner's input (who: 'polish' gets everything, 'broll' the pace and the layout)."""
    out = []
    for n in refs(pdir):
        d, by = described(pdir, n)
        m = n['measured']
        by_txt = {'gemini': 'Gemini watched and heard it', 'claude': 'Claude looked at its pictures'}.get(by)
        if not by_txt:
            by_txt = f"only measured ({n.get('not_sent') or 'no description'})" + (
                f": look at {FOLDER}/{n['id']}/{n['sheets'][0]}" if n.get('sheets') else '')
        head = (f"REFERENCE {n['id']} (his pick for this video: copy from it before the style card's amounts): {_src(n)}; "
                f"he said: \"{n.get('asked') or 'copy how it is edited'}\"; {by_txt}. Its seconds are the clip's own "
                "(from its start): copy the kind of moment, not the second")
        out.append(head)
        out.append(f"  measured: {m['cuts_per_min']:g} cuts a minute (shortest shot {m['shot_s']['shortest']:g} s), "
                   f"{len(m['moves'])} zoom(s)/move(s); {sound_txt(m)}")
        if not d:
            continue
        if d.get('summary'):
            out.append(f"  what it does: {d['summary']}")
        out += [f'  - copy: {c}' for c in d.get('copy') or []]
        if who == 'broll':
            out += [f"  {k}: {d[k]}" for k in ('layout',) if d.get(k)]
            if d.get('pace'):
                out.append('  pace: ' + '; '.join(f'{k} {v}' for k, v in d['pace'].items()))
            continue
        for g in d.get('graphics') or []:
            out.append(f"  graphic +{g['at'] if g['at'] is not None else '?'} s ({g['kind']}): {g['what']}"
                       + ''.join(f'; {k} {g[k]}' for k in ('motion', 'where', 'sound') if g.get(k))
                       + (f"; colours {' '.join(g['colours'])}" if g.get('colours') else ''))
        if d.get('text_style'):
            out.append('  words on screen: ' + '; '.join(f"{k} {' '.join(v) if isinstance(v, list) else v}"
                                                         for k, v in d['text_style'].items()))
        if d.get('colours'):
            out.append('  colours: ' + ', '.join(f'{r} {c}' for r, c in d['colours'].items())
                       + f" (his pop-ups take them only when he says so: python run.py colours {Path(pdir).name} --pick reference)")
        if d.get('sounds'):
            out.append('  sounds: ' + '; '.join(f"+{s['at']} s {s['what']}" + (f" ({s['with']})" if s.get('with') else '')
                                                for s in d['sounds'][:12]))
        for k in ('music', 'layout'):
            if d.get(k):
                out.append(f'  {k}: {d[k]}')
        if d.get('pace'):
            out.append('  pace: ' + '; '.join(f'{k} {v}' for k, v in d['pace'].items()))
        if d.get('transitions'):
            out.append('  transitions: ' + '; '.join(d['transitions']))
        if d.get('cannot'):
            out.append("  EditKaro can't make: " + '; '.join(d['cannot']))
    return out


def show(pdir, n):
    """A reference's notes, in plain words, for the chat."""
    d, by = described(pdir, n)
    m = n['measured']
    L = [f"{n['id']}  {_src(n)}  (you said: \"{n.get('asked') or '-'}\")",
         f"   measured: {m['cuts_per_min']:g} cuts a minute, shortest shot {m['shot_s']['shortest']:g} s, "
         f"{len(m['moves'])} zoom(s)/move(s); {sound_txt(m)}"]
    if m.get('colours'):
        L.append('   its colours: ' + ' '.join(c['hex'] for c in m['colours'][:6]))
    L.append(f"   pictures: {FOLDER}/{n['id']}/" + ', '.join(n.get('sheets') or []))
    if not d:
        L.append(f"   not described yet: {n.get('not_sent') or '-'}")
        L.append(f"   -> Claude looks at the pictures and writes {FOLDER}/{n['id']}/claude.json (the same shape as "
                 f"Gemini's answer), then python run.py refclip {Path(pdir).name} --check {n['id']}")
        return '\n'.join(L)
    L.append(f"   {'Gemini (' + str((n.get('gemini') or {}).get('model')) + ')' if by == 'gemini' else 'Claude'}: {d['summary']}")
    L += [f'   - {c}' for c in d['copy']]
    if d.get('cannot'):
        L.append("   can't copy: " + '; '.join(d['cannot']))
    return '\n'.join(L)


# ---------------------------------------------------------------- the command

def parse_time(text):
    from .edits import parse_time as pt
    return pt(str(text))


def add(pdir, src, a, b, asked='', mine=False, no_gemini=False):
    """A new reference clip: the stretch fetched, measured, drawn, and described by Gemini when it may be sent."""
    kind, where = source_of(src)
    if b <= a:
        die('the end (--to) must come after the start (--from)')
    if b - a > LONG_S:
        print(f'! {fmt_ts(b - a)} is long for one moment: Gemini looks at it at {fps_for(b - a):g} pictures a second '
              '(a shorter stretch, the part you mean, is seen in more detail)')
    rid = next_id(pdir)
    d = root(pdir) / rid
    d.mkdir(parents=True, exist_ok=True)
    clip = d / 'clip.mp4'
    source = {'kind': kind}
    if kind == 'file':
        from .common import probe
        dur = float(probe(str(where)).get('duration') or 0)
        if dur and a >= dur:
            shutil.rmtree(d, ignore_errors=True)
            die(f'the file is only {fmt_ts(dur)} long')
        source.update({'file': str(where), 'title': where.stem})
        print(f'-> {rid}: {where.name} {fmt_ts(a)}-{fmt_ts(b)}', flush=True)
        cut_file(where, a, b, clip)
    else:
        info = link_info(where)
        if info.get('duration') and a >= info['duration']:
            shutil.rmtree(d, ignore_errors=True)
            die(f"the video is only {fmt_ts(info['duration'])} long")
        mine = mine or is_mine(info)
        source.update({'link': where, 'title': info.get('title'), 'channel': info.get('channel')})
        print(f"-> {rid}: \"{info.get('title')}\" {fmt_ts(a)}-{fmt_ts(b)}: downloading only that stretch ...", flush=True)
        fetch(where, a, b, clip)
    print('   measuring it (cuts, zooms, colours, sounds) ...', flush=True)
    n = {'id': rid, 'source': source, 'from': round(a, 2), 'to': round(b, 2), 'asked': asked.strip(), 'mine': bool(mine),
         'made': datetime.datetime.now().isoformat(timespec='seconds'), 'measured': measure(clip)}
    n['sheets'] = sheets(clip, d, a)
    ask_gemini(pdir, n, no_gemini)
    save_json(d / 'notes.json', n)
    return n


def find(pdir, rid):
    n = next((x for x in refs(pdir) if x['id'].lower() == str(rid).lower()), None)
    if not n:
        die(f"no reference {rid} for this video (python run.py refclip {Path(pdir).name} lists them)")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('source', nargs='?', help='the video\'s link, or a video file on this computer')
    ap.add_argument('--from', dest='start', help='where the moment starts (0:45, 45, 1:02:03)')
    ap.add_argument('--to', dest='end', help='where it ends')
    ap.add_argument('--notes', default='', help='what to copy from it, in your words ("copy its motion graphics")')
    ap.add_argument('--mine', action='store_true', help='your own video: never sent to Gemini')
    ap.add_argument('--no-gemini', action='store_true', help='code and Claude only, this time')
    ap.add_argument('--again', metavar='R1', help='Gemini watches it again')
    ap.add_argument('--check', metavar='R1', help="check Claude's refclip/R1/claude.json and show the notes")
    ap.add_argument('--drop', metavar='R1', help='forget one')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.drop:
        n = find(pdir, a.drop)
        shutil.rmtree(root(pdir) / n['id'], ignore_errors=True)
        print(f"-> {n['id']} forgotten ({_src(n)})")
        return
    if a.again:
        n = find(pdir, a.again)
        ask_gemini(pdir, n, a.no_gemini)
        save_json(root(pdir) / n['id'] / 'notes.json', n)
        print(show(pdir, n))
        return
    if a.check:
        n = find(pdir, a.check)
        raw = load_json(root(pdir) / n['id'] / 'claude.json')
        d = clean(raw)
        if not d or not d['copy']:
            die(f"{FOLDER}/{n['id']}/claude.json: needs at least \"summary\" and \"copy\" (a list of what to copy)")
        print(show(pdir, n))
        return
    if a.source:
        if a.start is None or a.end is None:
            die('give the moment: --from 0:45 --to 1:20')
        n = add(pdir, a.source, parse_time(a.start), parse_time(a.end), a.notes, a.mine, a.no_gemini)
        print(show(pdir, n))
        print(f'next: the plan says what it copies (brief.json "reference"); the B-roll planner and polish read it. '
              f'Its colours for the pop-ups only when you say so: python run.py colours {pdir.name} --pick reference')
        return
    rs = refs(pdir)
    if not rs:
        print('no reference clips for this video. Give one: python run.py refclip <project> <link> --from 0:45 --to 1:20 '
              '--notes "copy its motion graphics"')
    for n in rs:
        print(show(pdir, n))


if __name__ == '__main__':
    main()
