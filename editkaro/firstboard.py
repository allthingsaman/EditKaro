"""The first storyboard (2.1.0): the main places of a full edit, before any clip is searched.

    python run.py storyboard <project> --first              the page: storyboard/first.html (+ first.txt for Claude)
    python run.py storyboard <project> --first --approve    the owner said "go ahead": the search may start

The owner (2026-12-14): "it give you a rough idea that with a purple pages that there goes this versus this fighting
sequence, there goes this person smiling clip ... we would show that pre b-roll storyboard". After his yes to the
plan, the B-roll planner decides where each picture goes; this page shows every one of those places as a still of him
at that moment, with what he says there and a purple sketch of what will cover him (full screen, a box beside him, a
corner, a ring, a pile or a wall of photos, a GIF), plus the opening and the plan's effects. He changes it by place
number ("Place 4: keep my face"); only after his yes do the researchers, the search and the judges run, and they
follow it. The storyboard before Resolve (`storyboard <project>`) then names what came out different ("Place 7: no
good clip found yet").

The way back: settings "first_storyboard": false (straight from the plan to the search, as before 2.1.0), or
`broll <project> --anyway` for one search.
"""
import datetime
import hashlib
import html
import json
from pathlib import Path

from .common import die, fmt_ts, load_json, save_json, settings

JOIN_S = 1.0                         # things within 1 s of each other are one place
PURPLE = (76, 29, 149)
SHADES = (PURPLE, (109, 40, 217), (91, 33, 182), (124, 58, 237))   # a ring's or a pile's photos, one from the next
STYLE_WORDS = {'edge': 'one after another in a ring around your face',
               'pile': 'piling up one on another, tilted, until they cover the whole screen',
               'cover': 'a wall of photos in rows, until it covers the whole screen'}
CORNER_BOX = {'top-left': (0.2, 0.22), 'top-right': (0.8, 0.22), 'bottom-left': (0.2, 0.75),
              'bottom-right': (0.8, 0.75)}


def _dir(pdir):
    d = Path(pdir) / 'storyboard'
    d.mkdir(parents=True, exist_ok=True)
    return d


def items(pdir):
    """The B-roll plan's items with their clean time ("at"), as `broll --check` resolves them; those cut out or removed
    by him left out."""
    from .broll import check_plan
    if not (Path(pdir) / 'plan.json').exists() and not list((Path(pdir) / 'broll' / 'parts').glob('plan-part-*.json')):
        die(f'no B-roll plan yet: python run.py broll {Path(pdir).name} --plan, then the planner helpers')
    plan, problems = check_plan(pdir, quiet=True)
    if problems:
        die(f'the plan has problems: python run.py broll {Path(pdir).name} --check')
    return [it for it in plan.get('items', []) if 'at' in it and not it.get('dropped') and not it.get('removed_by_you')]


def say_item(it):
    """One item in plain words: what it shows, where, how long."""
    t = it.get('type')
    what = str(it.get('what') or it.get('describe') or '').strip().rstrip('.')
    dur = float(it.get('dur') or 0)
    if t == 'keep_face':
        return f"Your face stays here, no picture{': ' + what if what else ''}"
    if t == 'gif_slot':
        return f"A GIF ({it.get('emotion')}): {what}, about {dur:.0f} s ({it['id']})"
    lay = it.get('layout', 'full')
    where = ('over your face, full screen' if t == 'face_cover' else
             'in a box beside you' if lay == 'side' else
             f"small, in the {it.get('corner', 'top-right').replace('-', ' ')} corner" if lay == 'corner' else
             'full screen')
    return f"{what} ({where}, about {dur:.0f} s; {it['id']})"


def say_ring(group):
    style = next((s for s in ('pile', 'cover') if any(g.get('ring_style') == s for g in group)), 'edge')
    whats = '; '.join(str(g.get('what') or '').strip().rstrip('.') for g in group)
    return (f"{len(group)} photos, {STYLE_WORDS[style]}: {whats} ({group[0]['id']}-{group[-1]['id']})", style)


def places(pdir, timeline):
    """[{'n', 't', 'line', 'words', 'what': [...], 'ids': [...], 'draw': [...]}]: the opening, every planned picture
    (a ring of photos as one), the plan's effects; things within JOIN_S of each other are one place."""
    from .storyboard import _line_info, _num
    events = []
    co = timeline.get('cold_open')
    op = (load_json(Path(pdir) / 'cut.json', {}) or {}).get('opening') or {}
    if co:
        events.append((0.0, f"Cold open: {co['lines'][0]}-{co['lines'][1]} plays first (\"{co['say'][:90]}\"), then the "
                            'video from the start', ['opening'], [], round(float(co['t0']) + 0.5, 3)))
    elif op.get('kind') == 'start_at':
        events.append((0.0, f"Opens at {op.get('line')} (the warm-up before it is cut)", ['opening'], [], None))
    else:
        events.append((0.0, 'Opens as recorded', ['opening'], [], None))
    rings = {}
    for it in sorted(items(pdir), key=lambda x: x['at']):
        if it.get('layout') == 'ring' and it.get('type') != 'gif_slot':
            rings.setdefault(str(it.get('ring') or 'R1'), []).append(it)
            continue
        events.append((float(it['at']), say_item(it), [it['id']], [('item', it)], None))
    for name, group in rings.items():
        text, style = say_ring(group)
        events.append((float(group[0]['at']), text, [g['id'] for g in group], [('ring', group, style)], None))
    brief = load_json(Path(pdir) / 'brief.json', {}) or {}
    if brief.get('effects'):
        _, info = _line_info(pdir, timeline)
        for k, e in enumerate(brief['effects']):
            n = _num(e.get('line'))
            if n in info:
                events.append((float(info[n][2]), f"Effect: {e.get('what')}" + (f" ({e['why']})" if e.get('why') else ''),
                               [f"effect-{e.get('line')}"], [('effect', e)], None))
    events.sort(key=lambda e: e[0])
    out = []
    for t, text, ids, draw, still_t in events:
        if out and t - out[-1]['t'] <= JOIN_S and 'opening' not in out[-1]['ids']:
            out[-1]['what'].append(text)
            out[-1]['ids'] += ids
            out[-1]['draw'] += draw
            continue
        out.append({'t': round(t, 3), 'what': [text], 'ids': list(ids), 'draw': list(draw),
                    **({'still_t': still_t} if still_t is not None else {})})
    words, rows = _line_rows(pdir, timeline)
    for k, p in enumerate(out):
        p['n'] = k + 1
        at = p.get('still_t', p['t'])
        r = next((r for r in rows if r[2] <= at + 0.3 <= r[3] + 0.3), None) or next((r for r in rows if r[2] >= at), None)
        p['words'] = ' '.join(words[i]['w'] for i in r[1]) if r else ''
        p['line'] = f"L{r[0]['n']}" if r else None
    return out


def _line_rows(pdir, timeline):
    from .storyboard import _rows
    return _rows(pdir, timeline)


# ---------------------------------------------------------------- the stills (his picture, the purple sketch)

def _card(img, box, head, body, fill=PURPLE, angle=0):
    """A purple card (x0, y0, x1, y1 in pixels) with a head line and up to 3 lines of words, tilted by angle."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .polish import font_for
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = max(8, x1 - x0), max(8, y1 - y0)
    card = Image.new('RGBA', (w, h), (*fill, 238))
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255, 255), width=max(1, h // 60))
    size = max(9, min(22, h // 7, w // 14))
    if head:
        textdraw.text(card, (w // 2, h // 2 - (size if body else 0)), head, font_for(head, size), (255, 255, 255), anchor='mm')
    if body:
        small = font_for(body, max(8, size * 3 // 4))
        rows, cur = [], ''
        for word in str(body).split():
            if cur and d.textlength(cur + ' ' + word, font=small) > w * 0.86:
                rows.append(cur)
                cur = word
            else:
                cur = (cur + ' ' + word).strip()
        rows.append(cur)
        for k, r in enumerate(rows[:3]):
            textdraw.text(card, (w // 2, h // 2 + 4 + (size * 3 // 4 + 4) * k), r, small, (225, 215, 255), anchor='mm')
    if angle:
        card = card.rotate(float(angle), resample=Image.BICUBIC, expand=True)
    from .fit import _over                              # (a tilted card may reach past the frame's edge)
    _over(img, card, int((x0 + x1) / 2 - card.width / 2), int((y0 + y1) / 2 - card.height / 2))


def _tag(img, xy, words, fill):
    """A small coloured label (a GIF slot, an effect, 'your face stays')."""
    from PIL import ImageDraw
    from . import textdraw
    from .polish import font_for
    W, H = img.size
    f = font_for(words, max(9, H // 22))
    d = ImageDraw.Draw(img)
    tw = d.textlength(words, font=f)
    x, y = xy
    x = min(max(4, x), W - tw - 16)
    d.rounded_rectangle([x, y, x + tw + 12, y + H // 22 + 10], radius=6, fill=(*fill, 235))
    textdraw.text(img, (x + 6, y + 4), words, f, (255, 255, 255))


def still(pdir, timeline, place, cache):
    """His picture at that place (as the storyboard draws it, the background blur included) with the purple sketch."""
    from .broll import ring_boxes
    from .storyboard import still as base_still
    t = place.get('still_t', place['t'] + 0.3)
    t = min(t, max(0.0, float(timeline['duration']) - 0.1))
    img = base_still(pdir, timeline, t, cache, base_only=True).convert('RGBA')
    W, H = img.size
    tags = []
    for d in place['draw']:
        if d[0] == 'ring':
            group, style = d[1], d[2]
            boxes = ring_boxes(len(group), W, H, style)
            for k, b in enumerate(boxes):
                x0, x1 = (b['cx'] - b['w'] / 2) * W, (b['cx'] + b['w'] / 2) * W
                y0, y1 = (b['cy'] - b['h'] / 2) * H, (b['cy'] + b['h'] / 2) * H
                last = k == len(boxes) - 1 and style != 'edge'
                _card(img, (x0, y0, x1, y1), f"{len(group)} photos" if last else str(k + 1),
                      {'pile': 'piling up until the screen is covered',
                       'cover': 'a wall until the screen is covered'}.get(style, '') if last else '',
                      fill=SHADES[k % len(SHADES)], angle=b.get('angle', 0))
            continue
        if d[0] == 'effect':
            tags.append((f"Effect: {d[1].get('what')}"[:60], (190, 24, 93)))
            continue
        it = d[1]
        t_ = it.get('type')
        what = str(it.get('what') or it.get('describe') or '')
        if t_ == 'keep_face':
            tags.append(('Your face stays', (21, 128, 61)))
        elif t_ == 'gif_slot':
            tags.append((f"GIF: {it.get('emotion')}", (30, 64, 175)))
        elif it.get('layout') == 'side':
            _card(img, (W * 0.63, H * 0.2, W * 0.97, H * 0.8), f"{it['id']}: beside you", what)
        elif it.get('layout') == 'corner':
            cx, cy = CORNER_BOX.get(it.get('corner'), CORNER_BOX['top-right'])
            _card(img, (W * (cx - 0.17), H * (cy - 0.17), W * (cx + 0.17), H * (cy + 0.17)), it['id'], what)
        else:
            _card(img, (0, 0, W, H), f"{it['id']}: full screen, about {float(it.get('dur') or 0):.0f} s", what)
    for k, (words, fill) in enumerate(tags):
        _tag(img, (8, H - (k + 1) * (H // 22 + 16)), words, fill)
    return img.convert('RGB')


# ---------------------------------------------------------------- the page, the yes, the gate

def sig(pdir):
    """What the first storyboard shows: the plan's items, the effects and the opening."""
    keys = ('id', 'type', 'at', 'what', 'describe', 'layout', 'corner', 'ring', 'ring_style', 'dur', 'emotion')
    its = [{k: it.get(k) for k in keys} for it in items(pdir)]
    brief = load_json(Path(pdir) / 'brief.json', {}) or {}
    op = (load_json(Path(pdir) / 'cut.json', {}) or {}).get('opening')
    blob = json.dumps({'items': its, 'effects': brief.get('effects'), 'opening': op}, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(blob.encode('utf-8')).hexdigest()[:16]


def write_page(pdir, timeline, ps, d):
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    brief = load_json(Path(pdir) / 'brief.json', {}) or {}
    title = html.escape(project.get('title') or Path(pdir).name)
    cards = []
    for p in ps:
        lis = ''.join(f'<li>{html.escape(w)}</li>' for w in p['what'])
        cards.append(f'''<article id="p{p['n']}"><img src="first/P{p['n']:03d}.jpg" alt="Place {p['n']}" loading="lazy">
<div class="meta"><b>Place {p['n']}</b> <span>{fmt_ts(p['t'])}{' · ' + html.escape(p['line']) if p.get('line') else ''}</span></div>
<p class="words">“{html.escape(p['words'][:220])}”</p><ul>{lis}</ul></article>''')
    head = []
    if brief.get('understood'):
        head.append(f"<b>The video:</b> {html.escape(brief['understood'])}")
    if (brief.get('direction') or {}).get('name'):
        head.append(f"<b>How it feels:</b> {html.escape(brief['direction']['name'])}: "
                    f"{html.escape(brief['direction'].get('what', ''))}")
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>First storyboard: {title}</title><style>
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
</style></head><body><header><h1>First storyboard: {title}</h1>
<p>{len(ps)} places · {fmt_ts(float(timeline['duration']))} · made {datetime.datetime.now():%d %b %Y, %H:%M}</p>
{''.join(f'<p>{h}</p>' for h in head)}
<p class="how">Nothing is searched yet. Each place shows you at that moment, what you say there, and in purple what
will cover you there: a clip full screen, a box beside you, a small picture in a corner, a ring or a pile of photos.
Green: your face stays. Blue: a GIF. Pink: an effect. Everywhere else it's your face. Zooms, words on screen, sounds and
moving graphics come after the clips are found: you see them in the last storyboard.<br>
Happy with it? Tell Claude <b>“go ahead”</b>. A change? Say it by place number: <b>“Place 4: keep my face”</b>,
<b>“Place 9: a pile of photos”</b>, <b>“Place 12: a clip of her smiling, not crying”</b>, <b>“add a clip of the fight at
3:10”</b>.</p>
</header><main>{''.join(cards)}</main></body></html>'''
    (d / 'first.html').write_text(page, encoding='utf-8')


def build(pdir, quiet=False):
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    d = _dir(pdir)
    sd = d / 'first'
    sd.mkdir(exist_ok=True)
    for old in sd.glob('P*.jpg'):
        old.unlink()
    ps = places(pdir, timeline)
    if not quiet:
        print(f'-> {len(ps)} places: drawing a still for each (nothing searched yet) ...', flush=True)
    cache = {}
    for p in ps:
        still(pdir, timeline, p, cache).save(sd / f"P{p['n']:03d}.jpg", quality=82)
    write_page(pdir, timeline, ps, d)
    keep = [{k: p[k] for k in ('n', 't', 'line', 'words', 'what', 'ids')} for p in ps]
    save_json(d / 'first.json', {'sig': sig(pdir), 'made': datetime.datetime.now().isoformat(timespec='seconds'),
                                 'places': keep})
    lines = [f"Place {p['n']} {fmt_ts(p['t'])} {p.get('line') or ''} | {'; '.join(p['what'])} | \"{p['words'][:100]}\""
             for p in ps]
    (d / 'first.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    if not quiet:
        print(f"-> {d / 'first.html'}  (open it in your browser)  and  first.txt")
        print(f'next: the owner looks; "go ahead" ->  python run.py storyboard {pdir.name} --first --approve,  then '
              f'the researchers and the search (python run.py broll {pdir.name} --research)')
    return ps


def status(pdir):
    """'off' | 'approved' | 'waiting' (made for this plan, no yes yet) | 'changed' (the plan changed) | 'none'."""
    if not settings().get('first_storyboard', True):
        return 'off'
    d = Path(pdir) / 'storyboard'
    if (load_json(d / 'first-approved.json', {}) or {}).get('at'):
        return 'approved'
    made = load_json(d / 'first.json', {}) or {}
    if not made:
        return 'none'
    return 'waiting' if made.get('sig') == sig(pdir) else 'changed'


def approve(pdir, note=''):
    pdir = Path(pdir)
    made = load_json(pdir / 'storyboard' / 'first.json', {}) or {}
    if not made or made.get('sig') != sig(pdir):
        die(f'make the first storyboard for this plan first: python run.py storyboard {pdir.name} --first')
    save_json(_dir(pdir) / 'first-approved.json', {'sig': made['sig'], 'at': datetime.datetime.now().isoformat(timespec='seconds'),
                                                    'note': note, 'places': made['places']})
    print(f'-> the first storyboard is approved. next: the researchers and the search (python run.py broll {pdir.name} '
          '--research, then broll)')


def gate(pdir):
    """None when the B-roll research and search may start; otherwise what to do first. Only a full edit with an
    approved plan waits (an "add B-roll" alone doesn't); once he said yes, later changes to the plan (his own, the
    critic's fixes) never stop it again."""
    if not settings().get('first_storyboard', True):
        return None
    from .brief import approved
    if not approved(pdir):
        return None
    st = status(pdir)
    if st == 'approved':
        return None
    name = Path(pdir).name
    back = (f'(Or go on anyway: the same command with --anyway; settings.json "first_storyboard": false turns this '
            'step off.)')
    if st == 'waiting':
        return (f'The first storyboard waits for his yes: output/{name}/storyboard/first.html; then\n'
                f'  python run.py storyboard {name} --first --approve\n' + back)
    return (f'Show him the first storyboard before any search: python run.py storyboard {name} --first, then after his '
            f'"go ahead":\n  python run.py storyboard {name} --first --approve\n' + back)


def differences(pdir, timeline):
    """2.1.0: what came out different from the first storyboard he approved: [(place n, text)] (none without one)."""
    ap = load_json(Path(pdir) / 'storyboard' / 'first-approved.json', {}) or {}
    if not ap.get('places'):
        return []
    was = {}
    for p in ap['places']:
        for i in p.get('ids') or []:
            if i and i != 'opening' and not i.startswith('effect-'):
                was.setdefault(i, p['n'])
    plan = {it.get('id'): it for it in (load_json(Path(pdir) / 'plan.json', {}) or {}).get('items', [])}
    placed = {it.get('plan') for it in timeline['tracks'].get('V2') or []}
    marks = {m.get('id'): m for m in timeline.get('markers') or [] if m.get('by') == 'broll'}
    out = []
    for iid, n in sorted(was.items(), key=lambda kv: (kv[1], kv[0])):
        it = plan.get(iid) or {}
        what = str(it.get('what') or it.get('describe') or '').strip()[:70]
        if it.get('type') in ('keep_face', 'gif_slot'):
            continue
        if (marks.get(iid) or {}).get('color') == 'purple':
            out.append((n, f'{iid} ({what}): no good clip found yet, a purple card (todo.md says what to drop in)'))
        elif iid not in placed:
            why = ('you took it out' if it.get('removed_by_you') else
                   f"left out: {it['dropped']}" if it.get('dropped') else 'left out (no room next to the clips around it)')
            out.append((n, f'{iid} ({what}): {why}'))
    for it in timeline['tracks'].get('V2') or []:
        if it.get('plan') and it['plan'] not in was and not it.get('placeholder'):
            out.append((0, f"{it['plan']}: new since the first storyboard ({str(it.get('label') or '')[:70]})"))
    return out
