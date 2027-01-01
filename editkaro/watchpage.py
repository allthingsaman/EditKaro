"""EK-044 the watch page: the finished video, a button for every place to look at, what was decided for him, its storyboard, and boxes for his feedback.

    python run.py watch <project> [<project> ...]         put finished videos on the page; prints its link, and the file that opens it after a restart
    python run.py watch <project> --open                  the same, opens the browser and waits for his feedback (Claude: in the background)
    python run.py watch --feedback [<project>]            the feedback he wrote that nobody has worked on yet
    python run.py watch <project> --done "3:12" "<what was changed>"     one point of his feedback is done: the page shows it with its time
    python run.py watch --stop                            end the small program behind the link

The owner (28 Dec 2026): "I like this feature very much, that you will show your end result like that with all the timestamp where to check ...
whenever we run things on autopilot, this should come at the end ... give a feedbacks box as well below the video, like we did on storyboard. So
I can write my feedback there and send it to you, and it will then open in Claude and do the thing." The player "like the basic editor" (10 seconds
back and forward, the space bar), "the whole storyboard ... below with each frame", and one button that sends the main box and the cards' boxes together.

How it lives:
  - The page is served by a small program of its own (`--serve`), so it stays when the Claude window closes. It always has the same address and
    key, so an old link works again as soon as it runs.
  - After a restart of the computer nothing runs. The same page is therefore also a file, output/watch.html, which opens with a double click; and the
    first thing a new Claude session does here (`final --look`) starts the program again, with the same address.
  - The page's design and its player: web/watch/page.css and page.js.
  - "Send": the feedback is saved in output/<project>/watch/watch.json. A Claude that waits (`--open`) gets it at once. Nobody waits, or the page was
    opened as a file: the button opens Claude with the feedback in its box (Claude's own links: VS Code, the desktop app, the terminal), and he
    presses Enter. Those links only fill in the box; they never send.

Safety, as the storyboard's page does it: 127.0.0.1 only, the Host is checked, a key in the link and then a cookie other websites can't send, sending
needs the key in a header and this page's own Origin. It serves the page, the videos on it, their picture and the cards' pictures, nothing else.
The way back: settings.json "watch_page": false.
"""
import argparse
import datetime
import hashlib
import html
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .common import CACHE, OUTPUT, ROOT, clock, die, fmt_ts, load_json, project_dir, save_json, settings

PORTS = range(8700, 8710)            # the storyboards have 8710 and up
COOKIE = 'ekwatch'
MAX_BODY = 200_000                   # bytes a request may send
MAX_TEXT = 20_000                    # letters of one feedback
WAIT_S = 12 * 3600                   # Claude waits this long for an answer; the program behind the link ends this long after the last look
KEEP_DAYS = 7                        # a video he called good stays on the page this long
PIECE = 4 << 20                      # a video is sent in pieces: a browser keeps only six connections open, one hanging per video would fill them
WAITING_S = 8                        # Claude waits when it said so within the last ... seconds
EARLY_S = 3                          # a button starts the video this much before its place
LINK_MAX = 1900                      # letters a link may have (Windows and the browsers stop near 2,000): longer feedback goes over the clipboard
OPENS = {'vscode': ('VS Code', 'vscode://anthropic.claude-code/open?prompt='),
         'desktop': ('the Claude app', 'claude://code/new?folder={folder}&q='),
         'terminal': ('the terminal', 'claude-cli://open?cwd={folder}&q=')}


def wanted():
    return settings().get('watch_page', True) is not False


def home():
    return CACHE / 'watch'


def page_file():
    return OUTPUT / 'watch.html'


def path_of(pdir):
    return Path(pdir) / 'watch' / 'watch.json'


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def seconds_of(text):
    """'3:12', '1:02:03', '3:12.5' -> seconds; None when it is no time."""
    m = re.fullmatch(r'\s*(?:(\d+):)?(\d{1,3}):(\d{2}(?:\.\d+)?)\s*', str(text))
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def short(t):
    """3:12, as he reads and types it."""
    m, s = divmod(int(t), 60)
    h, m = divmod(m, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


# ---------------------------------------------------------------- what stands on the page

def film(pdir):
    from .autopilot import video_file
    return video_file(pdir)


def stamp(pdir):
    """Which version of the finished video this is ('' = none)."""
    f = film(pdir)
    return f'{f.name}-{f.stat().st_size}-{int(f.stat().st_mtime)}' if f else ''


def put_on(pdirs):
    """The videos go to the top of the page, in this order; a video saved again since he called it good is open again."""
    at = now()
    for k, pdir in enumerate(pdirs):
        if not film(pdir):
            die(f'{Path(pdir).name}: no finished video is saved yet: python run.py render {Path(pdir).name}')
        doc = load_json(path_of(pdir), {}) or {}
        doc.update(shown=at, place=k)
        if doc.get('film') != stamp(pdir):
            doc.update(film=stamp(pdir), good=None)
        save_json(path_of(pdir), doc)
        poster(pdir)
        card_pictures(pdir)
        from . import funshelves
        for x in funshelves.open_ones(pdir):                 # (the clips of a question play on the page that opens by a double click too)
            for c in x['lines']:
                funshelves.small(pdir, c['id'], c['file'])


def listed():
    """The projects on the page, the newest first."""
    out, limit = [], (datetime.datetime.now() - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    for f in OUTPUT.glob('*/watch/watch.json'):
        doc, pdir = load_json(f, {}) or {}, f.parent.parent
        if doc.get('shown') and film(pdir) and not (doc.get('good') and doc['good'] < limit):
            out.append((doc['shown'], -int(doc.get('place') or 0), pdir))
    return [p for *_, p in sorted(out, key=lambda x: x[:2], reverse=True)]


def poster(pdir):
    """The still picture before the video plays (made once for each version of the video)."""
    pdir, f = Path(pdir), film(pdir)
    jpg, mark = pdir / 'watch' / 'poster.jpg', pdir / 'watch' / 'poster.txt'
    if jpg.exists() and mark.exists() and mark.read_text(encoding='utf-8') == stamp(pdir):
        return jpg
    at = min((r['t'] for r in done_rows(pdir)), default=None)
    if at is None:
        at = duration(pdir) * 0.3
    jpg.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{at:.2f}', '-i', str(f), '-frames:v', '1', '-vf', 'scale=-2:720', '-q:v', '4', str(jpg)],
                       capture_output=True)
    if r.returncode == 0 and jpg.exists():
        mark.write_text(stamp(pdir), encoding='utf-8')
        return jpg
    return None


def duration(pdir):
    from .timeline import later
    t = load_json(Path(pdir) / 'timeline.json', {}) or {}
    return later(t, float(t['duration'])) if t.get('duration') else 0.0


def plain(why, what):
    """A place in his words: no plan numbers ("(U13)")."""
    what = re.sub(r'\s*\([A-Z]{1,3}\d+\)$', '', what or '').strip()
    return why[:1].upper() + why[1:] + (f' ({what})' if what else '')


def places(pdir):
    """[{'t', 'say'}] where he should look before he uploads it."""
    from . import lookfirst
    t = load_json(Path(pdir) / 'timeline.json', {}) or {}
    return [{'t': r['at'], 'say': plain(r['why'], r.get('what'))} for r in lookfirst.rows(pdir, t)] if t.get('tracks') else []


def done_rows(pdir):
    return sorted((load_json(path_of(pdir), {}) or {}).get('done') or [], key=lambda r: r['t'])


SAME_THING = re.compile(r'(?:Moving graphic|Sound) \w+: fun$')        # (the joke itself has its own line)


def beats(pdir, pictures=True):
    """The storyboard's cards: [{'n', 't' (the second in the finished video), 'pic' (the second its picture shows), 'line', 'ids', 'img', 'what', 'script'}];
    pictures: only those with a picture (out of the finished video, else the storyboard's own still)."""
    from .timeline import cold_open_parts, cold_open_tails, front_frames, rate, stops_of, tail_frames
    pdir, out = Path(pdir), []
    timeline = load_json(pdir / 'timeline.json', {}) or {}
    rows = (load_json(pdir / 'storyboard' / 'beats.json', {}) or {}).get('beats') or []
    if not rows or not timeline.get('fps'):
        return []
    fps, co, stops = float(rate(timeline['fps'])), timeline.get('cold_open') or {}, stops_of(timeline, finished=True)
    hooks, f, ours = [], 0, cards_mark(pdir) == stamp(pdir)
    if co:
        for part, tail in zip(cold_open_parts(co), cold_open_tails(co)):      # the opening's lines, one after the other
            hooks.append(f)
            f += int(part['len_f']) + sum(int(x.get('len_f') or 0) for x in tail)
    for b in rows:
        ids = [str(i) for i in b.get('ids') or []]
        hook = next((int(i[5:]) for i in ids if re.fullmatch(r'hook_\d+', i)), 0)
        clean = int(round(float(b['t']) * fps))
        if hook:
            at = hooks[min(hook, len(hooks)) - 1] if hooks else 0
        elif 'tv_break' in ids:
            at = int(co.get('len_f') or 0) + tail_frames(co)
        else:                                                                 # (a clip that stops the video begins where the video stops)
            at = front_frames(timeline) + clean + sum(int(s['len_f']) for s in stops if s['f'] < clean - 1)
        img = f'watch/cards/C{b["n"]:03d}.jpg' if ours else f'storyboard/stills/B{b["n"]:03d}.jpg'
        if not pictures or (pdir / img).is_file():
            out.append({'n': b['n'], 't': at / fps, 'line': b.get('line'), 'ids': [i for i in dict.fromkeys(ids) if not i.startswith('fun-')], 'img': img,
                        'what': [w for w in b.get('what') or [] if not SAME_THING.match(w)], 'script': ' '.join(text for _, text in b.get('script') or [])})
    out.sort(key=lambda x: x['t'])
    waits, more = [], front_frames(timeline)                                  # (where the video stops, in the finished video: a meme, a freeze, a black card)
    for s in stops:
        waits.append(((s['f'] + more) / fps, int(s['len_f']) / fps))
        more += int(s['len_f'])
    for b, after in zip(out, [x['t'] for x in out[1:]] + [duration(pdir)]):
        stop = next(((a, n) for a, n in waits if b['t'] - 0.05 <= a < after - 0.05), None) if not any(i.startswith('hook_') for i in b['ids']) else None
        b['pic'] = stop[0] + 0.6 * stop[1] if stop else b['t'] + min(2.0, 0.85 * max(0.0, after - b['t']))      # (late enough: a drawn joke is complete)
    return out


def cards_mark(pdir):
    f = Path(pdir) / 'watch' / 'cards' / 'film.txt'
    return f.read_text(encoding='utf-8') if f.exists() else ''


def card_pictures(pdir):
    """The cards' pictures out of the finished video itself (once for each version): a meme or a frozen picture shows as it is, the storyboard's still shows the game under it."""
    pdir, f, folder = Path(pdir), film(pdir), Path(pdir) / 'watch' / 'cards'
    if cards_mark(pdir) == stamp(pdir):
        return
    folder.mkdir(parents=True, exist_ok=True)

    def one(b):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{b["pic"]:.3f}', '-i', str(f), '-frames:v', '1', '-vf', 'scale=640:-2', '-q:v', '4', str(folder / f'C{b["n"]:03d}.jpg')],
                           capture_output=True)
        return r.returncode == 0
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(one, beats(pdir, pictures=False)))
    if got and all(got):
        (folder / 'film.txt').write_text(stamp(pdir), encoding='utf-8')


def draft_of(pdir):
    d = load_json(Path(pdir) / 'watch' / 'draft.json', {}) or {}
    return {'text': d.get('text') or '', 'cards': d.get('cards') or {}}


def facts(pdir):
    """Everything the page says about one video."""
    from . import autopilot, funshelves, viewers
    from .timeline import rate
    pdir = Path(pdir)
    p, doc, t = load_json(pdir / 'project.json', {}) or {}, load_json(path_of(pdir), {}) or {}, load_json(pdir / 'timeline.json', {}) or {}
    w, h = int(t.get('width') or 1920), int(t.get('height') or 1080)
    return {'project': pdir.name, 'title': p.get('video_name') or p.get('title') or pdir.name, 'seconds': duration(pdir), 'film': film(pdir), 'look': places(pdir),
            'done': done_rows(pdir), 'decided': autopilot.rows(pdir), 'unsure': autopilot.unsure(pdir), 'beats': beats(pdir), 'tall': h > w, 'shape': f'{w}/{h}',
            'fps': float(rate(t['fps'])) if t.get('fps') else 30.0, 'poster': (pdir / 'watch' / 'poster.jpg').exists(), 'good': doc.get('good'), 'draft': draft_of(pdir), 'kin': kin(pdir), 'viewers': viewers.page(pdir), 'lines': funshelves.open_ones(pdir), 'marks': autopilot.marks(pdir),
            'waits': [r for r in doc.get('feedback') or [] if not r.get('good') and not r.get('handled')]}


# ---------------------------------------------------------------- opening Claude

def surface():
    """Where he uses Claude: his setting, else what the running Claude says about itself (not in Claude's documents, so the page offers all three)."""
    want = str(settings().get('claude_app', 'auto')).lower()
    if want in OPENS:
        return want
    told = os.environ.get('CLAUDE_CODE_ENTRYPOINT', '')
    kept = load_json(home() / 'server.json', {}) or {}
    return 'vscode' if 'vscode' in told else 'desktop' if 'desktop' in told else 'terminal' if told == 'cli' else kept.get('surface') or 'vscode'


def links():
    """{'vscode': the link up to the text ...}"""
    return {k: v.format(folder=quote(str(ROOT), safe='')) for k, (_, v) in OPENS.items()}


# ---------------------------------------------------------------- the page

def asset(name):
    return (ROOT / 'web' / 'watch' / name).read_text(encoding='utf-8')


def e(x):
    return html.escape(str(x), quote=True)


SPEAKER = '<path d="M3 9v6h4l6 5V4L7 9z"/>'
ICONS = {'play': '<path d="M6 3.5v17l15-8.5z"/>', 'pause': '<path d="M5 4h5v16H5zM14 4h5v16h-5z"/>',
         'sound': SPEAKER + '<path class="ln" d="M16.5 8.5a5 5 0 0 1 0 7M19 5.5a9 9 0 0 1 0 13"/>', 'silent': SPEAKER + '<path class="ln" d="M16.5 9.5l5 5M21.5 9.5l-5 5"/>',
         'wide': '<path class="ln" d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>'}


def icon(name):
    return f'<svg class="{name}-i" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def stopped(text):
    """A sentence with its full stop ("... says 'Billi sahi thi.'" has one)."""
    text = text.strip()
    return text if re.search(r'''[.!?…]['"”’)]*$''', text) else text + '.'


def kin(pdir):
    """EK-046: the videos of the same stream and what a stranger gave each of them, side by side; '' when there is only one."""
    from . import morevideos
    got = morevideos.scores(pdir)
    if not got:
        return ''
    low = morevideos.weaker(pdir)
    return ('<div class="kin">' + ('<p><b>' + e(low) + '</b></p>' if low else '') + '<p>From the same stream, as a stranger who watched them would rate them:</p><ul>' + ''.join(
        f'<li{" class=" + chr(34) + "me" + chr(34) if r["this"] else ""}><b>{r["score"]:g}</b> of 10 · {e(r["title"])}{" (this one)" if r["this"] else ""}</li>' for r in got) + '</ul></div>')


def film_lines(f):
    """EK-054: the scenes where the two choosers did not agree: he may say which film line stands there. '' = no question."""
    from . import funshelves
    if not f['lines']:
        return ''
    q, rows = quote(f['project']), []
    for x in f['lines']:
        at, clips = short(x['t']), []
        for c in x['lines']:
            buttons = ''.join(f'<button type="button" class="pickline" aria-pressed="false" data-line="{e(x["id"])}" data-clip="{e(c["id"])}" data-note="{e(funshelves.note_of(x["id"], w, c["text"], c["id"], at))}">{w[:1].upper() + w[1:]}</button>' for w in funshelves.WORD)
            clips.append(f'<div class="fl"><video controls preload="none" playsinline src="{q}/polish/shelves/ask/{quote(c["id"])}.mp4#t=0.1"></video><p>{e(c["text"])}{" <small>(in the video now)</small>" if c["now"] else ""}</p><div>{buttons}</div></div>')
        rows.append(f'<div class="ask"><p><button type="button" class="t" data-t="{x["t"]:.2f}">{at}</button> {e(stopped(x["what"]))}</p><div class="fls">{"".join(clips)}</div></div>')
    return (f'<details open class="lines"><summary>Which film line here? ({len(rows)})</summary><p>I was not sure at these scenes. The first clip is in the video now. Say which one you would take, or leave it: nothing waits for it. '
            f'A line of your own: write it into your feedback with its time.</p>{"".join(rows)}</details>')


def section(f):
    """One video on the page: the player, its places, the main box, what was decided, the storyboard with a box a card, one button for all."""
    q, name, title = quote(f['project']), e(f['project']), e(f['title'])
    said = short(f['seconds']) if f['seconds'] else ''

    def row(r, change=True):
        t, words = short(r['t']), r.get('say') or r.get('what')
        return (f'<li><button type="button" class="t" data-t="{r["t"]:.2f}">{t}</button><span>{e(words)}</span>'
                + (f'<button type="button" class="edit" data-add="{e(t + " " + words + ": ")}">Change</button>' if change else '') + '</li>')

    def mark(r, kind):
        return (f'<button type="button" tabindex="-1" aria-hidden="true" class="{kind}" data-t="{r["t"]:.2f}" data-say="{e(short(r["t"]) + "  " + (r.get("say") or r.get("what")))}" '
                f'style="left:{100 * min(1.0, r["t"] / (f["seconds"] or 1)):.3f}%"></button>')
    side = ''
    if v := f['viewers']:                                    # SH-004: what the people who watched it did
        side = f'<h3>What your viewers did</h3><p>{e(v["head"])}</p>' + ''.join(f'<p>{said_}</p><ul>' + ''.join(row(r, change=False) for r in v[key]) + '</ul>'
                                                                               for said_, key in (('They went back to:', 'good'), ('They left here:', 'weak')) if v[key])
        side += '<p>No single moment stands out.</p>' if v['read'] and not v['good'] + v['weak'] else ''
    if m := f['marks']:                                      # EK-053: how clean the edit is, and how much strangers laughed
        side += f'<h3>The two marks</h3><p>{e(m["line"])}.' + (f' {e(m["agree"])}.' if m['agree'] else '') + '</p>'
        side += f'<p>{e(m["since"])}.</p>' if m['since'] else ''
        side += ('<p>It loses most of its fun here:</p><ul>' + ''.join(row(r) for r in m['places']) + '</ul>') if m['places'] else ''
    side += ('<h3>Done from your feedback</h3><ul class="his">' + ''.join(map(row, f['done'])) + '</ul>') if f['done'] else ''
    side += ('<h3>Look at this before you upload</h3><ul>' + ''.join(map(row, f['look'])) + '</ul>') if f['look'] else '<p>Nothing special to look at before you upload.</p>'
    decided = ''.join(f'<li><b>{e(stopped(r["what"]))}</b>' + (f' {e(stopped(r["why"][:1].upper() + r["why"][1:]))}' if r.get('why') else '')
                      + f' <button type="button" class="edit" data-add="{e(r.get("change") or "About " + chr(34) + r["what"] + chr(34) + ": ")}">Change this</button></li>' for r in f['decided'])
    more = f'<details><summary>What I decided for you ({len(f["decided"])})</summary><ol>{decided}</ol></details>' if decided else ''
    if f['unsure']:
        more += f'<details><summary>What I am not sure about ({len(f["unsure"])})</summary><ul class="un">' + ''.join(f'<li>{e(x)}</li>' for x in f['unsure']) + '</ul></details>'
    cards = ''.join(
        f'<article class="card" data-n="{b["n"]}" data-t="{b["t"]:.2f}"><button type="button" class="pic" data-t="{b["t"]:.2f}" data-early="0" aria-label="Play from {short(b["t"])}">'
        f'<img src="{q}/{b["img"]}" alt="" loading="lazy" style="aspect-ratio:{f["shape"]}"><b>{short(b["t"])}</b></button><div class="in">'
        + (f'<p>{e(b["script"])}</p>' if b['script'] else '') + '<ul>' + ''.join(f'<li>{e(x)}</li>' for x in b['what']) + '</ul>'
        f'<textarea data-n="{b["n"]}" aria-label="Your note on card {b["n"]}, {short(b["t"])}" placeholder="Change something here?">{e(f["draft"]["cards"].get(str(b["n"]), ""))}</textarea></div></article>'
        for b in f['beats'])
    more += film_lines(f)
    if cards:
        more += (f'</div><div class="side">{side}</div></div><div class="board"><h2>The storyboard</h2><p>Every moment where something changes, {len(f["beats"])} of them. Click a picture and the video plays from there. '
                 f'Another text, another style, something to take out: write it under its picture.</p><div class="cards">{cards}</div></div>')
    else:
        more += f'</div><div class="side">{side}</div></div>'
    note = ''
    if f['waits']:
        at = f['waits'][-1]['sent']
        note = f'You sent feedback on {at[8:10]}.{at[5:7]}. at {at[11:16]}. It is not done yet.'
    return f'''<section id="{name}" data-title="{title}" data-s="{f['seconds']:.2f}" data-fps="{f['fps']:g}"{' class="tall"' if f['tall'] else ''}>
<header><h2>{title}{' <small class="ok">looks good to you</small>' if f['good'] else ''}</h2><p>{e(' · '.join(x for x in (said, f['project']) if x))}</p>{f['kin']}</header>
<div class="row"><div><div class="stage"><div class="player"><video controls preload="none" playsinline{f' poster="{q}/watch/poster.jpg"' if f['poster'] else ''} src="{q}/{quote(f['film'].name)}"></video>
<div class="controls" hidden><div class="line"><i></i><i class="buf"></i><i class="at"></i><i class="knob"></i>{''.join(mark(r, 's') for r in f['look'])}{''.join(mark(r, 'd') for r in f['done'])}<span class="tip" hidden></span></div>
<div class="keys"><button type="button" class="play" aria-label="Play" title="Play or pause: space bar">{icon('play')}{icon('pause')}</button>
<span class="clock"><b>0:00</b> <small>/ {said}</small></span><span class="gap"></span><select aria-label="Speed"><option value="0.5">0.5x</option><option value="1" selected>1x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option><option value="2">2x</option></select>
<button type="button" class="mute" aria-label="Sound off" title="Sound on or off: M">{icon('sound')}{icon('silent')}</button><input type="range" min="0" max="1" step="0.05" value="1" aria-label="Volume"><button type="button" class="wide" aria-label="Full screen" title="Full screen: F">{icon('wide')}</button></div></div>
<button type="button" class="small">Close</button></div></div>
<p class="hint"><kbd>Space</kbd> play or pause · <kbd>←</kbd> <kbd>→</kbd> 10 seconds · <kbd>,</kbd> <kbd>.</kbd> one picture · <kbd>N</kbd> write the time into your feedback · <kbd>F</kbd> full screen · <kbd>M</kbd> sound off</p>
<div class="say"><label for="say-{name}">Your feedback on this video</label>
<textarea id="say-{name}" placeholder="Leave it empty if it is fine. One change a line, with its time: &quot;3:12: no meme there&quot;">{e(f['draft']['text'])}</textarea>
<button type="button" class="now">Write the time <b>0:00</b></button></div>{more}
<div class="bar"><span class="n"></span><button type="button" class="send">Send all my feedback</button><button type="button" class="good">Looks good</button><p class="msg" role="status">{e(note)}</p></div></section>'''


def page(pdirs, key=''):
    """The whole page. key: it is served and may send; without: the file, which opens Claude instead."""
    got = [facts(p) for p in pdirs]
    nav = ''.join(f'<a href="#{e(quote(f["project"]))}" data-p="{e(f["project"])}">{e(f["title"] if len(f["title"]) <= 34 else f["title"][:32].rstrip() + "…")}<small>{short(f["seconds"])}</small></a>'
                  for f in got)
    opens = json.dumps({'first': surface(), 'max': LINK_MAX, 'early': EARLY_S, 'links': {k: [OPENS[k][0], v] for k, v in links().items()}}).replace('</', '<\\/')
    body = ''.join(map(section, got)) or '<p>No finished video waits here. Videos made on autopilot come here by themselves.</p>'
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="ek" content="{e(key)}"><link rel="icon" href="data:,">
<title>{'Your finished videos' if len(got) != 1 else e(got[0]['title'])}</title><style>{asset('page.css')}</style></head><body data-stamp="{state(pdirs)}">{f'<nav>{nav}</nav>' if len(got) > 1 else ''}<main>{body}</main>
<button type="button" class="new" hidden>Something new is here: show it</button><script id="open" type="application/json">{opens}</script><script>{asset('page.js')}</script></body></html>'''


def state(pdirs):
    """Changes when a video, what was done, or the list changes (not when he types)."""
    from . import viewers
    parts = [(p.name, stamp(p), len(done_rows(p)), *([v['taken']] if (v := viewers.page(p)) else [])) for p in map(Path, pdirs)]
    return hashlib.sha1(json.dumps(parts).encode()).hexdigest()[:12]


WRITING = threading.Lock()


def write_file():
    """output/watch.html: the same page for a double click, also when nothing runs."""
    with WRITING:                                            # (he types on while the last words are being written)
        new = page_file().with_name('watch.html.new')
        new.write_text(page(listed()), encoding='utf-8')
        new.replace(page_file())
    return page_file()


# ---------------------------------------------------------------- his feedback

def keep(pdir, text, good=False, cards=None):
    """His feedback, saved: the main box and the storyboard's cards ({'13': "another text"}), each with what the card was. -> its row"""
    doc, cards = load_json(path_of(pdir), {}) or {}, cards or {}
    row = {'id': len(doc.get('feedback') or []) + 1, 'sent': now(), 'text': text.strip(), 'good': bool(good), 'film': stamp(pdir), 'seconds': round(duration(pdir), 1),
           'cards': [{**{k: b[k] for k in ('n', 'line', 'ids', 'what')}, 't': round(b['t'], 2), 'text': cards[str(b['n'])].strip()}
                     for b in (beats(pdir) if cards else []) if str(b['n']) in cards], 'taken': None, 'handled': None}
    doc['feedback'] = (doc.get('feedback') or []) + [row]
    doc['good'] = now() if good else None
    save_json(path_of(pdir), doc)
    (Path(pdir) / 'watch' / 'draft.json').unlink(missing_ok=True)
    return row


def open_rows(pdir, untaken=False):
    return [r for r in (load_json(path_of(pdir), {}) or {}).get('feedback') or [] if not r.get('handled') and not (untaken and r.get('taken'))]


def with_feedback(untaken=False):
    """Every project with feedback nobody has worked on."""
    return [f.parent.parent for f in sorted(OUTPUT.glob('*/watch/watch.json')) if open_rows(f.parent.parent, untaken)]


def about(b):
    """A card as Claude finds it again: "L24 (U13): Over the picture: Jatayu"."""
    return ' '.join(x for x in (b.get('line') or '', f"({', '.join(b['ids'])})" if b.get('ids') else '') if x) + ': ' + '; '.join(b.get('what') or [])[:200]


def moment(pdir, t):
    """What is in the finished video at second t: "beat 13, L24 (U13): ..." ('' = not known)."""
    rows = beats(pdir, pictures=False)
    b = next((b for b in reversed(rows) if b['t'] <= t + 0.5), rows[0] if rows else None)
    return f"beat {b['n']}, {about(b)}" if b else ''


def told(pdir):
    """His open feedback as lines for Claude, marked as taken."""
    pdir, doc = Path(pdir), load_json(path_of(pdir), {}) or {}
    title = (load_json(pdir / 'project.json', {}) or {}).get('video_name') or (load_json(pdir / 'project.json', {}) or {}).get('title') or pdir.name
    out, changes = [], False
    for r in doc.get('feedback') or []:
        if r.get('handled'):
            continue
        r['taken'] = r.get('taken') or now()
        if r.get('good'):
            out.append(f'LOOKS GOOD: "{title}" ({pdir.name}), {r["sent"][:16].replace("T", " ")}. Offer him the posting texts (post {pdir.name}); nothing else.')
            r['handled'] = now()
            continue
        changes = True
        old = '' if r.get('film') == stamp(pdir) else ' (about an older version of the video: its times may have moved)'
        out.append(f'FEEDBACK on "{title}" ({pdir.name}), {r["sent"][:16].replace("T", " ")}{old}:')
        for ln in r['text'].splitlines():
            m = re.match(r'\s*((?:\d+:)?\d{1,3}:\d{2})\b', ln)
            at = moment(pdir, seconds_of(m[1])) if m else ''
            out.append(f'  {ln}' + (f'\n      [{at}]' if at else ''))
        for c in r.get('cards') or []:
            out.append(f"  storyboard card {c['n']}, {short(c['t'])}: " + c['text'].replace('\n', '\n    ') + f'\n      [{about(c)}]')
        try:                                                 # EK-045: praise or refusal of a written joke is remembered, in his words (here, not when he sends it: the page's program may be older than this file)
            from . import funjokes
            out += funjokes.told_of(funjokes.from_page(pdir, r))
            from . import funshelves
            out += funshelves.from_page(pdir, r['text'])     # EK-054: which film line he wants at which scene
        except Exception as err:                             # (his feedback is never lost for it; Claude keeps it by hand)
            out.append(f'  ! what he says about a written joke could not be kept by itself ({type(err).__name__}: {err}): python run.py fun --loved --add "<the joke>" --why "<his words>" [--refused]')
    save_json(path_of(pdir), doc)
    if changes:
        out += ['The times are those of the finished video. Change only what he points at, keep his words (learn --asked), build, check and save the video again; then for each point:',
                f'  python run.py watch {pdir.name} --done "<time in the new video>" "<what was changed, a few words>"',
                f'  python run.py watch {pdir.name} --open     (in the background: the page tells him, and waits for the next feedback)']
    return out


def done(pdir, rows):
    """What was changed from his feedback, with its time in the new video; his open feedback is finished with it."""
    doc = load_json(path_of(pdir), {}) or {}
    had = {(round(r['t'], 1), r['what']) for r in doc.get('done') or []}
    for t, what in rows:
        s = seconds_of(t)
        if s is None:
            die(f'--done "<time>" "<what>": {t!r} is no time ("3:12")')
        if s > duration(pdir) + 1:
            die(f'--done: {t} is after the end of the video ({short(duration(pdir))})')
        if (round(s, 1), what.strip()) not in had:
            doc['done'] = (doc.get('done') or []) + [{'t': s, 'what': what.strip(), 'at': now()}]
    for r in doc.get('feedback') or []:
        if r.get('taken') and not r.get('handled'):
            r['handled'] = now()
    save_json(path_of(pdir), doc)


# ---------------------------------------------------------------- the small program behind the link

def listening():
    """Does a Claude wait for his feedback right now?"""
    f = home() / 'waiting'
    try:
        return time.time() - f.stat().st_mtime < WAITING_S
    except OSError:
        return False


def prompt_for(pdir):
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    return (f'My feedback on "{p.get("video_name") or p.get("title") or Path(pdir).name}" is ready. Read it with: python run.py watch {Path(pdir).name} --feedback '
            'and make the changes.')


class Site:
    def __init__(self, port, key):
        self.port, self.key, self.seen = port, key, time.time()

    def origins(self):
        return (f'http://127.0.0.1:{self.port}', f'http://localhost:{self.port}')

    def project(self, name):
        return next((p for p in listed() if p.name == name), None)

    def file(self, path):
        """The file a path of the page names, or None."""
        name, _, rest = unquote(path).lstrip('/').partition('/')
        pdir = self.project(name)
        if not pdir or not rest:
            return None
        f = film(pdir)
        if f and rest == f.name:
            return f
        if rest == 'watch/poster.jpg':
            return pdir / 'watch' / 'poster.jpg'
        if m := re.fullmatch(r'polish/shelves/ask/([\w-]+)\.mp4', rest):      # EK-054: a clip of a question
            from . import funshelves
            src = next((c['file'] for x in funshelves.open_ones(pdir) for c in x['lines'] if c['id'] == m[1]), None)
            return funshelves.small(pdir, m[1], src) if src else None
        return pdir / rest if re.fullmatch(r'storyboard/stills/B\d+\.jpg|watch/cards/C\d+\.jpg', rest) else None


KINDS = {'.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.mov': 'video/quicktime'}


def handler(site):
    class H(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        server_version = 'EditKaro'
        sys_version = ''

        def log_message(self, *args):
            pass

        def _send(self, code, body=b'', kind='text/plain; charset=utf-8', extra=None):
            self.send_response(code)
            for k, v in {'Content-Type': kind, 'Content-Length': str(len(body)), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                         'Referrer-Policy': 'no-referrer', **(extra or {})}.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def _json(self, data, code=200):
            self._send(code, json.dumps(data, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

        def _ours(self):
            return self.headers.get('Host', '') in (f'127.0.0.1:{site.port}', f'localhost:{site.port}')

        def _key_ok(self):
            for part in (self.headers.get('Cookie') or '').split(';'):
                k, _, v = part.strip().partition('=')
                if k == COOKIE and secrets.compare_digest(v.encode(), site.key.encode()):
                    return True
            return False

        def _film(self, f):
            """A file in pieces: the browser asks for the seconds it plays."""
            size = f.stat().st_size
            a, b, code = 0, size - 1, 200
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
            if m and (m[1] or m[2]):
                code = 206
                a, b = (int(m[1]), min(int(m[2]), b) if m[2] else min(b, int(m[1]) + PIECE - 1)) if m[1] else (max(0, size - int(m[2])), b)
                if a > b:
                    return self._send(416, extra={'Content-Range': f'bytes */{size}'})
            self.send_response(code)
            for k, v in {'Content-Type': KINDS.get(f.suffix.lower(), 'application/octet-stream'), 'Content-Length': str(b - a + 1), 'Accept-Ranges': 'bytes',
                         'Cache-Control': 'no-cache', 'X-Content-Type-Options': 'nosniff', **({'Content-Range': f'bytes {a}-{b}/{size}'} if code == 206 else {})}.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command == 'HEAD':
                return
            try:
                with open(f, 'rb') as src:
                    src.seek(a)
                    left = b - a + 1
                    while left > 0 and (piece := src.read(min(left, 1 << 18))):
                        self.wfile.write(piece)
                        left -= len(piece)
            except OSError:                                  # he jumped to another place, the browser hung up
                self.close_connection = True

        def do_GET(self):
            if not self._ours():
                return self._send(403, b'wrong host')
            u = urlsplit(self.path)
            k = (parse_qs(u.query).get('k') or [''])[0]
            if k:
                if not secrets.compare_digest(k.encode(), site.key.encode()):
                    return self._send(403, b'wrong key: open the link EditKaro printed')
                if u.path == '/alive':                       # (EditKaro itself asks)
                    return self._json({'code': CODE})
            if not k and not self._key_ok():
                return self._send(403, '<!doctype html><meta charset="utf-8"><title>EditKaro</title><p style="font:16px system-ui;margin:15vh auto;max-width:520px">'
                                       'This address is missing its key, so the page stays closed. Click the whole link in Claude (it has <b>?k=</b> in it), '
                                       'or double-click <b>watch.html</b> in the folder <b>output</b> of EditKaro.</p>'.encode(), 'text/html; charset=utf-8')
            site.seen = time.time()
            if u.path == '/':
                cookie = {'Set-Cookie': f'{COOKIE}={site.key}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000'} if k else {}
                return self._send(200, page(listed(), site.key).encode('utf-8'), 'text/html; charset=utf-8',      # (the key stays in the address: he copies it into another browser)
                                  {'Content-Security-Policy': "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'",
                                   'X-Frame-Options': 'DENY', **cookie})
            if u.path == '/state':
                return self._json({'stamp': state(listed())})
            f = site.file(u.path)
            return self._film(f) if f and f.is_file() else self._send(404, b'not here')

        do_HEAD = do_GET

        def do_POST(self):
            path = urlsplit(self.path).path
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                n = -1
            if not 0 < n <= MAX_BODY:
                self.close_connection = True
                return self._send(413, b'too big')
            raw = self.rfile.read(n)
            if not self._ours() or path not in ('/send', '/draft', '/stop'):
                return self._send(403, b'not here')
            header = secrets.compare_digest(self.headers.get('x-editkaro', '').encode(), site.key.encode())
            if path == '/stop':                              # only EditKaro itself: no browser sends this without an Origin
                if not header or self.headers.get('Origin'):
                    return self._send(403, b'not allowed')
                self._send(200, b'bye')
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
            if not (header and self._key_ok() and self.headers.get('Origin') in site.origins()
                    and self.headers.get('Sec-Fetch-Site', 'same-origin') == 'same-origin'):
                return self._send(403, b'not allowed')
            site.seen = time.time()
            try:
                body = json.loads(raw.decode('utf-8'))
                text, good, cards = body.get('text') or '', body.get('good') is True, body.get('cards') or {}
                pdir = site.project(str(body.get('project')))
                if not pdir:
                    raise ValueError('this video is not on the page any more')
                if not isinstance(text, str) or len(text) > MAX_TEXT:
                    raise ValueError(f'more than {MAX_TEXT} letters')
                known = {str(b['n']) for b in beats(pdir)} if cards else ()
                if not isinstance(cards, dict) or not all(k in known and isinstance(x, str) and len(x) <= MAX_TEXT for k, x in cards.items()):
                    raise ValueError('a note on a card that is not there')
                cards = {k: x for k, x in cards.items() if x.strip()}
                if path == '/send' and not good and not text.strip() and not cards:
                    raise ValueError('nothing was written')
            except (ValueError, AttributeError) as x:
                return self._send(400, str(x).encode('utf-8'))
            if path == '/draft':
                save_json(pdir / 'watch' / 'draft.json', {'text': text, 'cards': cards})
                write_file()                                 # (after a restart the file still has what he typed)
                return self._json({'ok': True})
            keep(pdir, text, good, cards)
            write_file()
            return self._json({'ok': True, 'listening': listening(), 'prompt': prompt_for(pdir)})
    return H


def code_mark():
    """Which version of EditKaro's page the program runs (an updated EditKaro starts it again)."""
    files = [Path(__file__).with_name(f'{n}.py') for n in ('watchpage', 'autopilot', 'lookfirst')] + sorted((ROOT / 'web' / 'watch').glob('page.*'))
    return hashlib.sha1(b''.join(f.read_bytes() for f in files)).hexdigest()[:12]


CODE = code_mark()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'                    # (on Windows "reuse" lets two programs share one address)


def run_server():
    """`--serve`: until --stop, or WAIT_S after the last look at the page."""
    doc = load_json(home() / 'server.json', {}) or {}
    site = httpd = None
    for port in dict.fromkeys([doc.get('port') or PORTS[0], *PORTS]):
        site = Site(port, doc['key'])
        try:
            httpd = Server(('127.0.0.1', port), handler(site))
            break
        except OSError:
            continue
    if not httpd:
        raise SystemExit('no free port for the watch page (8700 to 8709)')
    save_json(home() / 'server.json', {**doc, 'port': site.port, 'pid': os.getpid(), 'code': CODE, 'started': now()})

    def sleepy():
        while time.time() - site.seen < WAIT_S:
            time.sleep(60)
        httpd.shutdown()
    threading.Thread(target=sleepy, daemon=True).start()
    httpd.serve_forever()
    httpd.server_close()


def ask(doc, path, post=False):
    """A question to the running program; None = nobody there."""
    if not doc.get('port') or not doc.get('key'):
        return None
    url = f"http://127.0.0.1:{doc['port']}{path}" + ('' if post else f"?k={doc['key']}")
    req = urllib.request.Request(url, data=b'{}' if post else None, headers={'x-editkaro': doc['key']})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.read().decode('utf-8')
    except (OSError, urllib.error.URLError, ValueError):
        return None


def stop():
    return ask(load_json(home() / 'server.json', {}) or {}, '/stop', post=True) is not None


def ensure():
    """The program behind the link runs, with today's code. -> the address with its key, or None (then the file is the way)."""
    doc = load_json(home() / 'server.json', {}) or {}
    if not doc.get('key'):
        doc['key'] = secrets.token_urlsafe(24)
    doc['surface'] = surface()
    save_json(home() / 'server.json', doc)
    alive = ask(doc, '/alive')
    if alive and json.loads(alive).get('code') != CODE:
        stop()
        time.sleep(0.5)
        alive = None
    if not alive:
        cmd = [sys.executable, '-X', 'utf8', '-m', 'editkaro.watchpage', '--serve']
        kw = {'cwd': str(ROOT), 'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL, 'close_fds': True,
              'env': {k: v for k, v in os.environ.items() if k != 'EDITKARO_CLOCK'}}
        if os.name == 'nt':                                  # no window of its own, and it stays when the Claude window closes
            quiet = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
            try:
                subprocess.Popen(cmd, creationflags=quiet | subprocess.CREATE_BREAKAWAY_FROM_JOB, **kw)
            except OSError:
                subprocess.Popen(cmd, creationflags=quiet, **kw)
        else:
            subprocess.Popen(cmd, start_new_session=True, **kw)
        for _ in range(40):
            time.sleep(0.25)
            doc = load_json(home() / 'server.json', {}) or doc
            if alive := ask(doc, '/alive'):
                break
    return f"http://127.0.0.1:{doc['port']}/?k={doc['key']}" if alive else None


def show(pdirs):
    """The videos on the page, the program running, the file written. -> (the lines for him, the link or None)"""
    put_on(pdirs)
    f, base = write_file(), ensure()
    link = f'{base}#{quote(Path(pdirs[0]).name)}' if base else None
    out = ['Watch it, with a button for every place to look at, and write your feedback below the video:']
    out += [f'  {link}'] if link else []
    out += [f"  {'After a restart of the computer: ' if link else ''}double-click {f.resolve()}"]
    return out, link


def wait(seconds=WAIT_S):
    """Until feedback comes (or the time is over): its lines for Claude."""
    end, mark = time.time() + seconds, home() / 'waiting'
    mark.parent.mkdir(parents=True, exist_ok=True)
    try:
        while time.time() < end:
            mark.write_text(now(), encoding='utf-8')
            if got := with_feedback(untaken=True):
                return [ln for p in got for ln in told(p)]
            time.sleep(1)
    finally:
        mark.unlink(missing_ok=True)
    return []


def reminder():
    """One line a project for the start of a session: feedback nobody has worked on."""
    return [f'{p.name}: the owner wrote feedback on the watch page and nobody has worked on it: python run.py watch {p.name} --feedback' for p in with_feedback()]


def awake():
    """The start of a session: his old link works again after a restart, while a video on the page still waits for his word."""
    return ensure() if wanted() and any(not (load_json(path_of(p), {}) or {}).get('good') for p in listed()) else None


def main():
    ap = argparse.ArgumentParser(prog='run.py watch', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='*')
    ap.add_argument('--open', action='store_true', help='open the browser and wait for his feedback')
    ap.add_argument('--no-browser', action='store_true', help='with --open: only wait')
    ap.add_argument('--feedback', action='store_true', help='his feedback nobody has worked on yet')
    ap.add_argument('--done', nargs=2, action='append', metavar=('TIME', 'WHAT'), help='a point of his feedback is done (more than once: more points)')
    ap.add_argument('--stop', action='store_true', help='end the program behind the link')
    ap.add_argument('--serve', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.serve:
        return run_server()
    if a.stop:
        print('-> stopped' if stop() else '-> nothing was running')
        return None
    pdirs = [Path(project_dir(p)) for p in a.project]
    if a.done:
        if len(pdirs) != 1:
            die('--done needs one project')
        done(pdirs[0], a.done)
        put_on(pdirs)
        write_file()
        print(f'-> {len(done_rows(pdirs[0]))} change(s) stand on the page of {pdirs[0].name}')
        return None
    if a.feedback:
        got = pdirs or with_feedback()
        lines = [ln for p in got for ln in told(p)]
        print('\n'.join(lines) if lines else 'No feedback waits.')
        return None
    if not pdirs and not (pdirs := listed()):
        die('no finished video is on the page yet: python run.py watch <project>')
    lines, link = show(pdirs) if a.project else ([f'  {write_file().resolve()}'], ensure())
    print('\n'.join(lines + ([f'  {link}'] if link and not a.project else [])), flush=True)
    if a.open:
        if not a.no_browser:
            webbrowser.open(link or page_file().resolve().as_uri())
        if link:
            clock(waits=True)
            got = wait()
            print('\n'.join(got) if got else f'-> no feedback in {WAIT_S // 3600} hours. What he writes later is kept: python run.py watch --feedback')
    return None


if __name__ == '__main__':
    sys.exit(main())
