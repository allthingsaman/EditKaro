"""The first storyboard (2.1.0): the whole edit as planned, before any clip is searched.

    python run.py broll <project> --sketch                  every planned picture laid out as a purple card (what it
                                                            will show, how long, where), in its place on V2
    python run.py storyboard <project> --first              the page: storyboard/pre-broll-storyboard.html, called
                                                            "<the video's name>: storyboard before B-roll" (+ .txt)
    python run.py storyboard <project> --first --open       the page in the browser, with a box to answer at every
                                                            beat and one Submit (storyboard/first-replies.json)
    python run.py storyboard <project> --first --replies    his answers from the page, one line each
    python run.py storyboard <project> --first --approve    the owner said "go ahead": the search may start

The owner (2026-12-14): "storyboard is kind of your whole plan ... with all the purple screen where you are going to
use b-roll. I know that you haven't searched the b-roll yet, so you don't have clear idea what you gonna put, but you
have a low level idea that yeah, I will put something like that there. So you should show me all screen ... with the
hook, like video start from there, then the beep." After his yes to the short plan, the B-roll planner decides where
each picture goes and `broll --sketch` puts a purple card there (full screen, beside him, in a corner, a ring or a
pile of photos), so polish plans and draws everything else on top as usual (zooms, words on screen, sounds, music,
moving graphics, effects, the logo, the outro): the first storyboard is then the real storyboard of that plan, beat by
beat, with his words at every beat. He answers on the page (or in the chat); only after his yes do the researchers,
the search and the judges run, and `broll --place` swaps each card for the clip found (or a purple "still needed"
card). A sketch never reaches Resolve or a saved video (export, render, resolve and the critic refuse it).

The way back: settings "first_storyboard": false (straight from the plan to the search, as before 2.1.0), or
`broll <project> --anyway` for one search.
"""
import datetime
from fractions import Fraction
from pathlib import Path

from . import autopilot
from .common import die, fmt_ts, load_json, rate, save_json, settings

PURPLE = (76, 29, 149)
CARD_W = 960                         # a sketch card's size (portrait for a ring's or a pile's photo)
STYLE_WORDS = {'edge': 'in a ring around your face', 'pile': 'piling up, tilted, until they cover the whole screen',
               'cover': 'a wall of photos, until it covers the whole screen'}


def card_png(it, path, portrait=False):
    """A sketch card: purple, the item's id "to find", what it will show (and how long). -> path."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .polish import font_for
    W, H = (CARD_W * 3 // 4, CARD_W) if portrait else (CARD_W, CARD_W * 9 // 16)
    colour, soft = PURPLE, (233, 213, 255)
    head = f"{it['id']} · to find" + ('' if it.get('layout') == 'ring' else f", about {float(it.get('dur') or 0):.0f} s")
    what = str(it.get('what') or it.get('describe') or '').strip()
    if it.get('type') == 'map':                         # EK-032: only when it can't be drawn, with why
        head, what = f"{it['id']} · a map, not drawn", f"{what}. {it.get('not_shown') or ''}"
    if it.get('type') == 'proof':                       # EK-025: a proof card, in its own colour
        from .proof import card_words
        (colour, head, what), soft = card_words(it), (204, 251, 241)
    img = Image.new('RGB', (W, H), colour)
    d = ImageDraw.Draw(img)
    d.rectangle([6, 6, W - 7, H - 7], outline=tuple(min(255, c + 120) for c in colour) if colour != PURPLE
                else (196, 181, 253), width=4)
    textdraw.text(img, (W // 2, int(H * 0.16)), head, font_for(head, W // 18), soft, anchor='mm')
    top, bottom = int(H * 0.32), int(H * 0.93)           # the words fit between the head and the card's edge
    for size in range(W // (13 if portrait else 17), W // 40 - 1, -2):
        f = font_for(what, size)
        rows, cur = [], ''
        for word in what.split():
            if cur and d.textlength(cur + ' ' + word, font=f) > W * 0.88:
                rows.append(cur)
                cur = word
            else:
                cur = (cur + ' ' + word).strip()
        rows.append(cur)
        if len(rows) * (size + 6) <= bottom - top:
            break
    most = max(1, (bottom - top) // (size + 6))
    if len(rows) > most:                                  # still too long: the start, and "..."
        rows = rows[:most]
        rows[-1] = rows[-1].rstrip('.,;: ') + ' ...'
    y0 = top + ((bottom - top) - len(rows) * (size + 6)) // 2 + (size + 6) // 2
    for k, r in enumerate(rows):
        textdraw.text(img, (W // 2, y0 + k * (size + 6)), r, f, (255, 255, 255), anchor='mm')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def has_sketch(timeline):
    return any(it.get('sketch') for it in (timeline or {}).get('tracks', {}).get('V2') or [])


def refuse_sketch(timeline, pdir, what):
    """Stop `what` (export, render, resolve, the critic) while V2 holds the first storyboard's sketch cards."""
    if has_sketch(timeline):
        die(f'{what}: the B-roll is still the first storyboard\'s sketch (purple cards, nothing searched yet). After his '
            f'"go ahead": python run.py broll {Path(pdir).name} --research / broll {Path(pdir).name} (the search), '
            f'then broll {Path(pdir).name} --place and polish {Path(pdir).name} --build.')


def sketch(pdir, quiet=False):
    """Every planned picture (the B-roll plan, checked) as a purple card in its place on V2, laid out by the same rules
    as the clips will be (`broll.lay_out`: must-haves first, your face where it must stay), as long as planned; GIF
    slots as blue markers. -> the timeline (saved)."""
    from .broll import MIN_BROLL, RING_STEP, check_plan, corner_box, frame_span, lay_out, ring_boxes, word_gaps
    pdir = Path(pdir)
    plan, problems = check_plan(pdir, quiet=True)
    if problems:
        die(f'the plan has problems: python run.py broll {pdir.name} --check')
    timeline = load_json(pdir / 'timeline.json')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / fps)
    items = {it['id']: it for it in plan['items'] if not it.get('dropped') and not it.get('removed_by_you') and 'at' in it}
    keep = [(it['at'], it['at'] + float(it.get('dur', 0))) for it in items.values() if it['type'] == 'keep_face']
    cuts = [it['rec_in'] for it in timeline['tracks']['V1'][1:]]
    from . import maps, voiceonly                       # EK-032: a map is drawn already: the card is the map itself
    wanted = []
    for iid, it in items.items():
        if it['type'] in ('keep_face', 'gif_slot'):
            continue
        dur = float(it.get('dur', 3.0))
        rng = it.get('dur_range') or [max(MIN_BROLL, dur - 1), dur + 1]
        least = max(RING_STEP, rng[0]) if it.get('layout') == 'ring' else rng[0]
        wanted.append({'id': iid, 'priority': maps.turn(it), 't0': it['at'], 't1': it['at'] + dur,
                       'min': max(least, rng[0]), 'max': rng[1], 'cand_len': 1e9, 'least': least,
                       'boxed': it.get('layout') in ('corner', 'ring'), 'ring': it.get('layout') == 'ring'})
    if voiceonly.on(timeline):                          # EK-032: only his voice: each picture stays until the next one
        voiceonly.stretch(wanted, total)
        cuts = []
    placed, _ = lay_out(wanted, keep, cuts, word_gaps(timeline, words), total)
    sd = pdir / 'storyboard' / 'sketch'
    for old in sd.glob('*.png'):
        old.unlink()
    timeline['tracks']['V2'] = []
    timeline['media'] = {k: m for k, m in timeline['media'].items()
                         if m.get('kind') not in ('asset', 'still') or m.get('polish')}
    timeline['markers'] = [m for m in timeline['markers'] if m.get('by') != 'broll']
    for n, (iid, t0, t1) in enumerate(sorted(placed, key=lambda p: p[1]), 1):
        it = items[iid]
        png = maps.sketch(pdir, it, sd / f'{iid}.png') or card_png(it, sd / f'{iid}.png', portrait=it.get('layout') == 'ring')
        mid = f's{n}'
        timeline['media'][mid] = {'path': str(png), 'kind': 'still', 'sketch': True, 'edit_copy': None}
        rec_f, len_f = frame_span(t0, t1, fps)
        v = {'media': mid, 'src_in': 0.0, 'src_out': round(t1 - t0, 3), 'rec_in': round(float(Fraction(rec_f) / fps), 6),
             'rec_f': rec_f, 'len_f': len_f, 'plan': iid, 'layout': it.get('layout', 'full'), 'still': True,
             'sketch': True, 'label': f"{iid} {it.get('what') or ''}"[:80]}
        if it.get('layout') == 'corner':
            v['box'] = corner_box(it.get('corner'))
        if it.get('layout') == 'ring':
            v['ring'] = str(it.get('ring') or 'R1')
            if it.get('ring_style') in ('cover', 'pile'):
                v['ring_style'] = it['ring_style']
            if it.get('ring_style_cold_open'):          # the hook keeps its own look, as broll.place does
                v['ring_style_cold_open'] = it['ring_style_cold_open']
        timeline['tracks']['V2'].append(v)
    rings = {}
    for v in timeline['tracks']['V2']:
        if v.get('ring'):
            rings.setdefault(v['ring'], []).append(v)
    for group in rings.values():
        style = next((s for s in ('pile', 'cover') if any(v.get('ring_style') == s for v in group)), 'edge')
        front = next((v['ring_style_cold_open'] for v in group if v.get('ring_style_cold_open')), None)
        if front and front != style:
            for v, box in zip(group, ring_boxes(len(group), timeline['width'], timeline['height'], front)):
                v['box_cold_open'] = box
        for v, box in zip(group, ring_boxes(len(group), timeline['width'], timeline['height'], style)):
            v['box'] = box
            if box.get('w', box.get('scale', 1)) * timeline['width'] > box.get('h', box.get('scale', 1)) * timeline['height']:
                card_png(items[v['plan']], timeline['media'][v['media']]['path'])   # a wide photo: a wide card
    told = voiceonly.fill(pdir, timeline, words=words)  # ... and a red card where the plan has none
    for iid, it in items.items():
        if it['type'] == 'gif_slot':
            f = int(round(Fraction(it['at']).limit_denominator(100000) * fps))
            timeline['markers'].append({'at': round(it['at'], 3), 'frame': f, 'color': 'blue', 'id': iid, 'by': 'broll',
                                        'name': f'{iid} GIF slot', 'dur': float(it.get('dur', 1.5)), 'kind': 'broll',
                                        'what': it.get('describe'),
                                        'note': f"GIF: {it.get('describe')}, about {float(it.get('dur', 1.5)):.1f} s"})
    timeline['markers'].sort(key=lambda m: m['frame'])
    left = sorted(set(i for i, it in items.items() if it['type'] not in ('keep_face', 'gif_slot')) - {p[0] for p in placed})
    timeline['broll'] = {'sketch': True, 'placed': len(placed), 'left_out': left,
                         'placed_at': datetime.datetime.now().isoformat(timespec='seconds')}
    save_json(pdir / 'timeline.json', timeline)
    if not quiet:
        print(f"-> the plan's {len(placed)} picture(s) laid out as purple cards on V2 (nothing searched yet)"
              + (f"; no room for {', '.join(left)}" if left else ''))
        for ln in told:
            print(ln)
        print(f'next: the finishing plan (polish.json; the polish skill), python run.py polish {pdir.name} --build, then '
              f'python run.py storyboard {pdir.name} --first')
    return timeline


def say_ring(group):
    """A ring's or a pile's photos in plain words, with the invitation to name the people. -> (words, style)"""
    style = next((s for s in ('pile', 'cover') if any(g.get('ring_style') == s for g in group)), 'edge')
    whats = '; '.join(str(g.get('what') or '').strip().rstrip('.') for g in group if g.get('what'))
    return (f"{len(group)} photos, {STYLE_WORDS[style]}" + (f": {whats}" if whats else '')
            + ". I choose who, unless you name them in your answer", style)


# ---------------------------------------------------------------- the yes and the gate

def status(pdir, timeline=None):
    """'off' | 'approved' | 'waiting' (made for this edit, no yes yet) | 'changed' | 'none'."""
    if not settings().get('first_storyboard', True):
        return 'off'
    d = Path(pdir) / 'storyboard'
    if (load_json(d / 'first-approved.json', {}) or {}).get('at'):
        return 'approved'
    made = load_json(d / 'first.json', {}) or {}
    if not made:
        return 'none'
    from .storyboard import sig
    timeline = timeline or load_json(Path(pdir) / 'timeline.json')
    return 'waiting' if made.get('sig') == sig(timeline) else 'changed'


def approve(pdir, note=''):
    pdir = Path(pdir)
    st = status(pdir)
    if st in ('none', 'changed'):
        die(f'make the first storyboard for this plan first: python run.py storyboard {pdir.name} --first')
    made = load_json(pdir / 'storyboard' / 'first.json', {}) or {}
    save_json(pdir / 'storyboard' / 'first-approved.json',
              {'sig': made.get('sig'), 'at': datetime.datetime.now().isoformat(timespec='seconds'), 'note': note, **autopilot.sign(pdir, note),
               'beats': [{k: b.get(k) for k in ('n', 't', 'line', 'ids', 'what')} for b in made.get('beats') or []]})
    print(f'-> the first storyboard is approved. next: the researchers and the search (python run.py broll {pdir.name} '
          '--research, then broll)')


def gate(pdir):
    """None when the B-roll research and search may start; otherwise what to do first. Only a full edit with an
    approved plan waits (an "add B-roll" alone doesn't); once he said yes, later changes (his own, the critic's
    fixes) never stop it again."""
    if not settings().get('first_storyboard', True):
        return None
    from .brief import approved
    if not approved(pdir):
        return None
    st = status(pdir)
    if st == 'approved':
        return None
    name = Path(pdir).name
    back = ('(Or go on anyway: the same command with --anyway; settings.json "first_storyboard": false turns this '
            'step off.)')
    if st == 'waiting':
        return (f'The storyboard before B-roll waits for his yes: python run.py storyboard {name} --first --open '
                f'(output/{name}/storyboard/pre-broll-storyboard.html); then\n'
                f'  python run.py storyboard {name} --first --approve\n' + back)
    return (f'Show him the first storyboard before any search: python run.py broll {name} --sketch, the finishing plan '
            f'and polish {name} --build, python run.py storyboard {name} --first; after his "go ahead":\n'
            f'  python run.py storyboard {name} --first --approve\n' + back)


def differences(pdir, timeline):
    """What came out different from the first storyboard he approved: [(beat n there, text)] (none without one)."""
    from . import maps
    ap = load_json(Path(pdir) / 'storyboard' / 'first-approved.json', {}) or {}
    if not ap.get('beats'):
        return []
    plan = {it.get('id'): it for it in (load_json(Path(pdir) / 'plan.json', {}) or {}).get('items', [])}
    was = {}
    for b in ap['beats']:
        for i in b.get('ids') or []:
            if i in plan:
                was.setdefault(i, b['n'])
    placed = {it.get('plan') for it in timeline['tracks'].get('V2') or [] if not it.get('sketch')}
    marks = {m.get('id'): m for m in timeline.get('markers') or [] if m.get('by') == 'broll'}
    out = []
    for iid, n in sorted(was.items(), key=lambda kv: (kv[1], kv[0])):
        it = plan.get(iid) or {}
        if it.get('type') in ('keep_face', 'gif_slot') or (it.get('type') == 'proof' and not it.get('removed_by_you')):
            continue                                    # (a proof card without its page: proofpages.final_note says why)
        what = str(it.get('what') or it.get('describe') or '').strip()[:70]
        if (marks.get(iid) or {}).get('color') == 'purple':
            out.append((n, f'{iid} ({what}): no good clip found yet, a purple card (todo.md says what to drop in)'))
        elif iid not in placed:
            why = ('you took it out' if it.get('removed_by_you') else
                   f'not drawn: {maps.why_not(pdir, it)}' if it.get('type') == 'map' and not it.get('dropped') else
                   f"left out: {it['dropped']}" if it.get('dropped') else 'left out (no room next to the clips around it)')
            out.append((n, f'{iid} ({what}): {why}'))
    for it in timeline['tracks'].get('V2') or []:
        if it.get('plan') and it['plan'] not in was and not it.get('placeholder') and not it.get('sketch'):
            out.append((0, f"{it['plan']}: new since the first storyboard ({str(it.get('label') or '')[:70]})"))
    return out


def replies_text(pdir, first=True):
    """His answers from the page (storyboard/first-replies.json or replies.json), one line each, for Claude."""
    f = Path(pdir) / 'storyboard' / ('first-replies.json' if first else 'replies.json')
    r = load_json(f, {}) or {}
    if not r:
        return f'no answers yet ({f.name})'
    out = [f"{'FIRST STORYBOARD' if first else 'STORYBOARD'} answers, sent {str(r.get('submitted', ''))[:16]}: "
           + ('LOOKS GOOD (go ahead)' if r.get('approve') else 'changes')]
    if (r.get('general') or '').strip():
        out.append(f"ALL: {r['general'].strip()}")
    from .proof import replies_note
    for x in r.get('replies') or []:
        if (x.get('reply') or '').strip() or x.get('source'):
            out.append(f"Beat {x.get('n')} {fmt_ts(float(x.get('t') or 0))} {x.get('line') or ''} "
                       f"[{', '.join(x.get('ids') or [])}]: {str(x.get('reply') or '').strip()}{replies_note(x)}")
    return '\n'.join(out)
