"""EK-052 The fun that is in the picture, not in his words: a look by somebody who hears nothing, the quiet stretches, and a count beside his earlier videos.

    python run.py fun <project> --look             pictures of the finished cut for ONE fresh helper (editkaro-fun-finder) who gets no word he said; run again:
                                                   its answer checked, and what it saw with a ready place for each (--look --again: a new look)
    python run.py fun <project> --quiet            every stretch without anything that is longer than usual in his earlier videos, with what is seen in it
    python run.py fun <project> --count            this video's memes, jokes and music beside his earlier videos', and how many came from the picture

The editor reads the transcript first, so he finds what he talks about. The best jokes of the videos he liked came from something else: somebody in the game who
did nothing, a small message nobody read, a row of bad luck. So a second pair of eyes goes through the cut in every video made to entertain, not only in a
thin one. It gets pictures, the words the game itself writes, and nothing else: with the transcript it would laugh where he laughs.

What it finds is no joke yet. The editor puts it beside his own list; where both have something for one place, both become ideas ("versions") of one entry, and
the judge picks without knowing which is which. "from": "picture" | "words" on an entry (or on each of its ideas) and "seen": "P34" stay for the count.

No number here is a rule. Off: settings "fun_from_picture": false, and mode "basic": no look, no line about it, the editor's input as before.
"""
import datetime
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import funjokes, gaming, modes
from .common import die, load_json, project_dir, rate, save_json, settings

EVERY_S, MOST = 6.0, 170       # a picture every so many seconds, a long video fewer: so many in all
CLOSER, CLOSE_MIN = (-0.4, 0.8, 2.0), 2.0      # around a strong moment these pictures too; so many moments a minute at most
TILE, HEAD, COLS, ROWS = (520, 292), 22, 3, 5  # a page as large as a helper gets it to see (1568 pixels)
ALWAYS = 0.25                  # a text on this share of the pictures is the game's own display
TEXTS, LONG = 10, 90           # so many texts of a picture are told, so long
KINDS = ('funny', 'unlucky', 'absurd', 'beautiful', 'bystander', 'message')
FROM = ('picture', 'words')
COMES_BACK = 3                 # a running joke needs this many places
QUIET_S = 20.0                 # without an earlier video to measure: this long without anything is worth a look
LATEST = 20.0                  # an anchor's "after" (fun.AFTER)
COUNTED = ('joke', 'freeze', 'black', 'title', 'meme', 'music', 'look', 'sound')


def on(pdir):
    """Does somebody look for what is funny in the picture of this video? (one made to entertain; settings "fun_from_picture", or its mode)"""
    from . import fun
    return bool(fun.on(pdir)) and fun.entertaining(pdir) and modes.value(pdir, 'fun_from_picture', settings()) is not False


def _file(pdir):
    return funjokes.folder(pdir) / 'seen.json'


# ---------------------------------------------------------------- the pictures

def recorded(timeline, t):
    """The recording's second at the clean second t (None: a clip that is not the recording)."""
    f = float(rate(timeline['fps']))
    for it in timeline['tracks']['V1']:
        if it.get('rec_range') and it['rec_f'] / f <= t < (it['rec_f'] + it['len_f']) / f:
            return round(it['rec_range'][0] + t - it['rec_f'] / f, 3)
    return None


def strong(pdir, timeline):
    """Where code measured that something happens in the game or in his face: [(clean second, what)], in the order of the video ([]: not measured)."""
    from . import opening
    g = opening.of_video(pdir)
    if g is None:
        return []
    sig, end = opening.signals(g, load_json(Path(pdir) / 'transcript' / 'words.json') or []), len(g['change']) / opening.R
    got = opening.moments(sig, 0.0, end, skip=opening._out_of(timeline, 0.0, end), most=max(1, round(CLOSE_MIN * float(timeline['duration']) / 60)))
    return sorted((round(c, 2), opening.reason(m)) for m in got if (c := gaming.clean_of(timeline, m['t'])) is not None)


def times(timeline, close):
    """The clean seconds of the pictures: evenly, and closer around the strong moments."""
    total = float(timeline['duration'])
    near = sorted({round(t + d, 2) for t in close for d in CLOSER if 0 <= t + d < total - 0.1})
    near = [t for k, t in enumerate(near) if not k or t - near[k - 1] >= 0.5]
    step = max(EVERY_S, total / max(20, MOST - len(near)))
    even = [round(step * (k + 0.5), 2) for k in range(int(total / step + 0.5)) if step * (k + 0.5) < total - 0.1]
    return sorted(near + [t for t in even if all(abs(t - x) >= 1.0 for x in near)])


def _tile(img, head):
    import cv2
    (w, h), out = TILE, np.full((HEAD + TILE[1], TILE[0], 3), 30, np.uint8)
    cv2.putText(out, head, (8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    if img is not None:
        k = min(w / img.shape[1], h / img.shape[0])
        small = cv2.resize(img, (max(1, int(img.shape[1] * k)), max(1, int(img.shape[0] * k))), interpolation=cv2.INTER_AREA)
        y, x = HEAD + (h - small.shape[0]) // 2, (w - small.shape[1]) // 2
        out[y:y + small.shape[0], x:x + small.shape[1]] = small
    return out


def pictures(pdir, timeline, ts, say=print):
    """look-01.jpg ...: every picture with its number and time. -> (the pages' names, what is written on each picture)"""
    import cv2

    from . import vision
    d, page, names, texts = funjokes.folder(pdir), [], [], []
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob('look-*.jpg'):
        old.unlink()

    def out():
        while len(page) % COLS:
            page.append(np.full_like(page[0], 30))
        img = np.concatenate([np.concatenate(page[k:k + COLS], 1) for k in range(0, len(page), COLS)], 0)
        names.append(f'look-{len(names) + 1:02d}.jpg')
        cv2.imencode('.jpg', cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(d / names[-1])
        page.clear()
    with ThreadPoolExecutor(4) as ex:                       # (a few at a time: a whole video of large pictures doesn't fit into the memory)
        for k in range(0, len(ts), 8):
            for n, (t, img) in enumerate(zip(ts[k:k + 8], ex.map(lambda t: funjokes.still(pdir, timeline, t), ts[k:k + 8])), k + 1):
                texts.append([] if img is None else [x for x, _ in vision.read_lines(cv2.cvtColor(img, cv2.COLOR_RGB2BGR))])
                page.append(_tile(img, f'P{n}   {funjokes.stamp(t)}'))
                if len(page) == COLS * ROWS:
                    out()
            if k and k % 40 == 0:
                say(f'   {k} of {len(ts)} pictures')
    if page:
        out()
    return names, texts


def screen_words(texts, ts, story):
    """What the game itself writes, as lines: what is always there once, then what is new on each picture. `story`: what its characters say, told by itself."""
    from .gamecut import alike
    from .gamescan import plain
    count = {}
    for some in texts:
        for p in {plain(x) for x in some}:
            count[p] = count.get(p, 0) + 1
    need = max(4, ALWAYS * len(texts))
    always, out, before = {p for p, n in count.items() if n >= need}, [], []
    first = {}
    for some in texts:
        for x in some:
            first.setdefault(plain(x), x)
    if shown := [first[p] for p in sorted(always, key=lambda p: -count[p]) if len(p) >= 3]:
        out.append('  nearly always there: ' + ' | '.join(f'"{x[:LONG]}"' for x in shown[:12]))
    for n, (t, some) in enumerate(zip(ts, texts), 1):
        new = [x for x in some if len(plain(x)) >= 3 and plain(x) not in always and not any(alike(x, y) for y in before) and not any(abs(t - at) <= 8 and (alike(x, ln) or plain(x) in plain(ln)) for at, ln in story)]
        if new:
            out.append(f'  P{n} {funjokes.stamp(t)}  ' + ' | '.join(f'"{x[:LONG]}"' for x in new[:TEXTS]))
        before = some
    return out


# ---------------------------------------------------------------- the helper's input and its answer

def look(pdir, again=False, say=print):
    """`--look`: the input for the helper, or its answer taken, or what it saw once more."""
    pdir = Path(pdir)
    if not on(pdir):
        from . import fun
        die('nobody looks for the fun in the picture here: ' + ('this video is not made to entertain' if not fun.on(pdir) or not fun.entertaining(pdir) else modes.why(pdir, 'fun_from_picture')))
    timeline, f, d = load_json(pdir / 'timeline.json') or die(f'no edit yet: python run.py cut {pdir.name}'), _file(pdir), funjokes.folder(pdir)
    if f.exists() and not again:
        try:
            doc = load_json(f)
        except ValueError:
            doc = {}
        if not (doc or {}).get('taken') and not take(pdir, timeline, say):
            return
        say('\n'.join(told(pdir, timeline)))
        return
    if f.exists():
        f.replace(d / f'seen-before-{1 + len(list(d.glob("seen-before-*.json")))}.json')
    close = strong(pdir, timeline)
    ts = times(timeline, [t for t, _ in close])
    say(f'   {len(ts)} pictures of the finished cut, and what is written on them ...')
    pages, texts = pictures(pdir, timeline, ts, say)
    story = gaming.same_lines(gaming.happened(pdir, timeline)['story'])
    L = ['PICTURES OF ONE GAMING VIDEO, in its order. Nothing here says what the player talks about: what counts is what is to be seen.', f'WRITE: {funjokes.told(pdir, "seen.json")}',
         f'PICTURES: {", ".join(funjokes.told(pdir, p) for p in pages)}',
         f'P1 to P{len(ts)}: the number and the time stand over each picture. The video is {funjokes.stamp(float(timeline["duration"]))} long, a picture about every {max(1, round(max(EVERY_S, float(timeline["duration"]) / max(20, MOST))))} '
         'seconds, some closer together where the game suddenly moves or gets loud.']
    if words := screen_words(texts, ts, story):
        L += ['', 'WRITTEN IN THE PICTURE by the game (read by a machine, single letters may be wrong; a text is told when it is new):', *words]
    if story:
        L += ['', 'WHAT THE CHARACTERS OF THE GAME SAY (its subtitles):', *(f'  {funjokes.stamp(t)}  "{ln[:140]}"' for t, ln in story)]
    (d / 'look-input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    save_json(d / 'look-asked.json', {'day': datetime.date.today().isoformat(), 'duration': timeline['duration'], 'pictures': {f'P{n}': [t, recorded(timeline, t)] for n, t in enumerate(ts, 1)}})
    say(f'-> {len(ts)} pictures on {len(pages)} pages. Start ONE fresh editkaro-fun-finder helper: "Input: {funjokes.told(pdir, "look-input.txt")}", and not a word more: not what the video is about, not what he says. '
        f'Then this command again: python run.py fun {pdir.name} --look')


def read(doc, asked):
    """The answer, checked. -> (the finds, [what is wrong])"""
    got = doc.get('seen') if isinstance(doc, dict) else None
    if not isinstance(got, list):
        return [], ['the file needs {"seen": [{"picture": "P12", "kind": "unlucky", "who": "...", "what": "..."}, ...]}']
    out, bad = [], []
    if not got and len(funjokes.norm(doc.get('why'))) < 12:
        bad.append('nothing seen at all? Then "why" says it in one sentence')
    for n, x in enumerate(got, 1):
        if not isinstance(x, dict):
            bad.append(f'no. {n} is no {{...}}')
            continue
        p = str(x.get('picture') or '').strip().upper()
        if p not in asked:
            bad.append(f'no. {n}: "picture" is one of P1 to P{len(asked)}, not "{x.get("picture")}"')
        elif x.get('kind') not in KINDS:
            bad.append(f"{p}: \"kind\" is one of {', '.join(KINDS)}")
        elif len(funjokes.norm(x.get('what'))) < 12:
            bad.append(f'{p}: "what" is missing: what is to be seen there, one sentence')
        elif len(funjokes.norm(x.get('who'))) < 3:
            bad.append(f'{p}: "who" is missing: who or what it is, as somebody would find it in the picture')
        else:
            t, rec = asked[p]
            out.append({'picture': p, 't': t, 'rec': rec, **{k: ' '.join(str(x[k]).split())[:300] for k in ('kind', 'who', 'what', 'thought', 'back') if x.get(k)}})
    return sorted(out, key=lambda x: x['t']), bad


def take(pdir, timeline, say=print):
    """The helper's answer, checked, into the same file with the seconds. -> True, or False when it goes back"""
    d, f = funjokes.folder(pdir), _file(pdir)
    asked = (load_json(d / 'look-asked.json', {}) or {}).get('pictures') or {}
    try:
        got, bad = read(load_json(f), asked)
    except ValueError as err:
        got, bad = [], [f'it is no good JSON ({err})']
    if bad:
        say(f'-> the answer goes back to the SAME helper ({funjokes.told(pdir, "seen.json")}): ' + '; '.join(bad[:12]))
        return False
    for b in {x['back'] for x in got if x.get('back')}:
        if sum(x.get('back') == b for x in got) < COMES_BACK:
            for x in got:
                if x.get('back') == b:
                    del x['back']                           # (twice is a repeat, no running joke: each stays a find of its own)
    save_json(f, {'taken': datetime.datetime.now().isoformat(timespec='seconds'), 'seen': got, **({'why': str(load_json(f).get('why'))[:300]} if not got else {})})
    return True


# ---------------------------------------------------------------- what the editor reads

def finds(pdir, timeline):
    """What was seen, at its second in the cut as it is now; what was cut out since is gone. None: nobody looked yet."""
    try:
        doc = load_json(_file(pdir), {}) or {}
    except ValueError:
        return None
    if not doc.get('taken'):
        return None
    out = []
    for x in doc.get('seen') or []:
        t = gaming.clean_of(timeline, x['rec']) if x.get('rec') is not None else x['t'] if x['t'] < float(timeline['duration']) else None
        if t is not None:
            out.append({**x, 't': round(t, 2)})
    return sorted(out, key=lambda x: x['t'])


def place_for(t, words, lines, timeline, events=()):
    """A ready anchor for a second in which nobody has to speak: the last word before it, and so many seconds after. '' = none within reach"""
    from .polish import _anchor, word_span
    best = None
    for ln in lines.values():
        for i in range(ln['i0'], ln['i1'] + 1):
            b = word_span(timeline, words[i])[1]
            if b is not None and t - LATEST <= b <= t + 0.5 and (best is None or b > best[0]):
                best = (b, ln, i)
    if best:
        b, ln, i = best
        for k in range(4):                                  # (a word that is there twice: with the ones before it)
            if i - k < ln['i0']:
                break
            an = {'line': f"L{ln['n']}", 'say': ' '.join(words[j]['w'] for j in range(i - k, i + 1))}
            got = _anchor(an, words, lines, timeline)
            if isinstance(got, dict) and abs(got['t_word_end'] - b) < 0.05:
                return f'"anchor": {{"line": "{an["line"]}", "say": "{an["say"]}"}}, "after": {max(-1.0, t - b):.1f}'
    near = min(((abs(t - at), i, at) for i, at in dict(events).items() if -1.0 <= t - at <= LATEST), default=None)
    return f'"anchor": {{"event": "{near[1]}"}}, "after": {t - near[2]:.1f}' if near else ''


def _speech(pdir):
    pdir = Path(pdir)
    return load_json(pdir / 'transcript' / 'words.json') or [], {f"L{ln['n']}": ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []}


def told(pdir, timeline):
    """What was seen, for the editor: each with a ready place."""
    from . import fun
    rows, (words, lines), name = finds(pdir, timeline), _speech(pdir), Path(pdir).name
    if not rows:
        return [f"-> the one who looked at the pictures found nothing: {(load_json(_file(pdir)) or {}).get('why') or ''}"]
    ev, back = fun.events(pdir, timeline), {}
    for x in rows:
        if x.get('back'):
            back.setdefault(x['back'], []).append(x)
    L = [f"WHAT IS SEEN IN THE PICTURE ({len(rows)} moments, found by somebody who heard not one word; no jokes yet, and no order to use them):"]
    for x in rows:
        at = place_for(x['t'], words, lines, timeline, ev)
        L.append(f"  {x['picture']} {funjokes.stamp(x['t'])}  [{x['kind']}{', comes back: ' + x['back'] if x.get('back') else ''}] {x['who']}: {x['what']}" + (f" -> \"{x['thought']}\"" if x.get('thought') else '')
                 + (f'\n      {at}' if at else '\n      (nobody speaks near it: anchor it on a line before it)'))
    for b, some in back.items():
        L.append(f"  COMES BACK {b}: " + ', '.join(f"{x['picture']} {funjokes.stamp(x['t'])}" for x in some) + f": {some[0]['who']}: a running joke when each time adds something (\"running\": true)")
    L += ['Put them beside your own list of moments, and look at the picture before you write. The same place in both lists: ONE entry with ideas of both in its "versions", each idea with its own "from": "picture" or "words"; the judge '
          'isn\'t told which is which, and the better one wins, also against his own line. A place only the picture has: an entry of its own. Every entry (or idea) says "from", one of these also "seen": "' + rows[0]['picture'] + '".',
          f'after the first pass: python run.py fun {name} --quiet, and --count']
    return L


def lines(pdir, timeline):
    """The one line in polish-input.txt ([] when it is switched off: the input as before)."""
    if not on(pdir):
        return []
    rows, name = finds(pdir, timeline), Path(pdir).name
    if rows is None:
        return [f'JOKES FROM THE PICTURE (EK-052): nobody looked at the pictures yet. python run.py fun {name} --look, now: one fresh helper who hears nothing; your own list of moments (from his words) can be made meanwhile. '
                'Every entry (or idea in "versions") says "from": "picture" or "words".']
    return [f"JOKES FROM THE PICTURE (EK-052): somebody who heard nothing found {len(rows)} moments" + (f", {len({x['back'] for x in rows if x.get('back')})} things come back" if any(x.get('back') for x in rows) else '')
            + f'. First make your own list from his words, then read theirs: python run.py fun {name} --look. Where both have the same place, both are ideas of ONE entry ("versions"), each with its "from": "picture" or "words"; the better one wins, '
            'also against his own line. Every entry says "from".']


def check(pdir, plan, timeline):
    """`polish --check`'s notes, never a stop."""
    if not on(pdir):
        return []
    items, name, out = [x for x in plan.get('fun') or [] if isinstance(x, dict)], Path(pdir).name, []
    if finds(pdir, timeline) is None:
        out.append(f'nobody looked for the fun in the picture yet: python run.py fun {name} --look (one fresh helper who hears nothing; its finds compete with yours)')
    none = [str(x.get('id')) for x in items if x.get('kind') != 'music' and not _origins(x)]
    if none and len(none) < len(items):
        out.append(f"\"from\" is missing: {', '.join(none[:12])}{' ...' if len(none) > 12 else ''}: \"picture\" or \"words\" (for his next review: which kind does he like)")
    elif none:
        out.append('no entry says "from": "picture" or "words" yet (for his next review: which kind does he like)')
    now, before = _clips(items, timeline), [_clips(v['plan'].get('fun') or [], v['timeline']) for v in earlier(pdir)]
    if len(before) > 2 and now < min(before):                # (EK-053: nine clips in seven and a half minutes, "you have used less amount of clips")
        out.append(f'fewer clips than in any of his {len(before)} earlier videos: {now:.1f} a minute, theirs {min(before):.1f} to {max(before):.1f}. No number to reach; but where does a written line stand that a clip everybody knows says better?')
    left = [q for q in quiet(pdir, plan, timeline)['rows'] if not q['why']]
    if left:
        out.append(f"{len(left)} long stretch(es) without anything, nobody said why: python run.py fun {name} --quiet")
    return out


def _clips(items, timeline):
    """Clips that fill the picture or lie over it, a minute of the clean cut."""
    return sum(isinstance(x, dict) and x.get('kind') == 'meme' for x in items) / max(0.5, float(timeline['duration']) / 60)


def _origins(x):
    """{'picture', 'words'}: where an entry's ideas come from (an entry with several: all of them)."""
    return {v.get('from') for v in ([x, *x['versions']] if isinstance(x.get('versions'), list) else [x]) if isinstance(v, dict)} & set(FROM)


# ---------------------------------------------------------------- the quiet stretches

def covered(timeline):
    """[(from, to)] in clean seconds: where something of the fun layer is seen or heard in a video that is built. A stop is a point: the video waits."""
    f, T = float(rate(timeline['fps'])), timeline.get('tracks') or {}
    out = [(s['f'] / f, s['f'] / f) for s in timeline.get('stops') or []]
    return out + [(x['rec_f'] / f, (x['rec_f'] + x['len_f']) / f) for k, is_ours in (('V6', lambda x: x.get('graphic') == 'fun'), ('A2', lambda x: x.get('kind') == 'fun_music'), ('A3', lambda x: x.get('mood') == 'fun'))
                  for x in T.get(k) or [] if is_ours(x)]


def planned(pdir, plan, timeline):
    """The same for the plan as it is written now, built or not (a joke that waits for the judge counts with its first idea)."""
    from . import fun
    words, _ = _speech(pdir)
    jobs = fun.resolve(pdir, {**plan, 'fun': funjokes.settle(pdir, plan.get('fun') or [], 0)[0]}, timeline, funjokes.anchors(pdir, timeline, words), words)[0]
    return [(j['t'], j['t'] + (0.0 if j['stop'] else j['s'])) for j in jobs]


def gaps(spans, total):
    """[(from, to)] without anything, the video's beginning and end too."""
    out, at = [], 0.0
    for a, b in sorted(spans) + [(total, total)]:
        if a > at:
            out.append((at, min(a, total)))
        at = max(at, b)
    return out


def earlier(pdir):
    """His other videos that are made to entertain and built: [{'name', 'plan', 'timeline', 'pdir'}], the newest first."""
    from . import fun
    out, me = [], Path(pdir).resolve()
    for p in sorted(me.parent.glob('*/polish.json'), key=lambda p: p.stat().st_mtime, reverse=True):
        d = p.parent
        if d.name == me.name or not (d / 'timeline.json').exists():
            continue
        try:
            plan, timeline = load_json(p) or {}, load_json(d / 'timeline.json') or {}
            if plan.get('fun') and timeline.get('polish') and covered(timeline) and fun.entertaining(d):
                out.append({'name': d.name, 'pdir': d, 'plan': plan, 'timeline': timeline})
        except (ValueError, KeyError, TypeError, AttributeError):      # (a broken or half-deleted project counts for nothing)
            continue
    return out


def longest(v):
    return max((b - a for a, b in gaps(covered(v['timeline']), float(v['timeline']['duration']))), default=0.0)


def quiet(pdir, plan, timeline, before=None):
    """{'limit', 'videos': so many measured, 'rows': [{'a', 'b', 'why'}]}. The limit is what is usual: the middle of the longest quiet stretches of his earlier
    videos (one of them has a single stretch of 34 s: with the longest of all nothing would ever be found)."""
    before = earlier(pdir) if before is None else before
    limit = statistics.median([longest(v) for v in before]) if before else QUIET_S
    rows = [{'a': a, 'b': b, 'why': ''} for a, b in gaps(planned(pdir, plan, timeline), float(timeline['duration'])) if b - a > limit + 0.05]
    _, lines_ = _speech(pdir)
    for x in plan.get('quiet') or []:
        if not isinstance(x, dict) or len(funjokes.norm(x.get('why'))) < 4:
            continue
        t = _second(x, lines_, timeline)
        for r in rows:
            if t is not None and r['a'] - 0.5 <= t <= r['b'] + 0.5:
                r['why'] = ' '.join(str(x['why']).split())
    return {'limit': limit, 'videos': len(before), 'rows': rows}


def _second(x, lines_, timeline):
    """{"line": "L45"} or {"at": "3:20"} -> the clean second"""
    if ln := lines_.get(str(x.get('line') or '')):
        got = [c for k in range(3) if (c := gaming.clean_of(timeline, ln['s'] + (ln['e'] - ln['s']) * (k + 0.5) / 3)) is not None]
        return got[0] if got else None
    try:
        t = 0.0
        for part in str(x.get('at')).split(':'):
            t = t * 60 + float(part)
        return t
    except ValueError:
        return None


def quiet_told(pdir, plan, timeline):
    got, name = quiet(pdir, plan, timeline), Path(pdir).name
    words, lines_ = _speech(pdir)
    usual = f"the usual longest one of {got['videos']} earlier videos of his" if got['videos'] else 'no earlier video of his to measure yet'
    if not got['rows']:
        return [f"-> no stretch without anything is longer than {got['limit']:.0f} s ({usual})"]
    seen, big = finds(pdir, timeline) or [], strong(pdir, timeline)
    used = {v.get('seen') for x in plan.get('fun') or [] if isinstance(x, dict) for v in [x, *(x.get('versions') or [])] if isinstance(v, dict)}
    L = [f"QUIET STRETCHES: {len(got['rows'])} without anything, longer than {got['limit']:.0f} s ({usual}; a pointer, no rule):"]
    for n, r in enumerate(got['rows'], 1):
        inside = [(k, c) for k, ln in lines_.items() if (c := _second({'line': k}, lines_, timeline)) is not None and r['a'] <= c <= r['b']]
        inside = [k for k, _ in sorted(inside, key=lambda x: x[1])]
        said = f"  {inside[0]} \"{lines_[inside[0]]['text'][:60]}\" to {inside[-1]} \"{lines_[inside[-1]]['text'][:60]}\"" if inside else '  he says nothing in it'
        L.append(f" {n}. {funjokes.stamp(r['a'])} to {funjokes.stamp(r['b'])} ({r['b'] - r['a']:.0f} s){said}")
        L += [f"      seen: {x['picture']} {funjokes.stamp(x['t'])} {x['who']}: {x['what']}" + (f" -> \"{x['thought']}\"" if x.get('thought') else '') for x in seen if r['a'] <= x['t'] <= r['b'] and x['picture'] not in used]
        if hot := [f'{funjokes.stamp(t)} {what}' for t, what in big if r['a'] <= t <= r['b']]:
            L.append(f"      measured: {'; '.join(hot)}")
        if r['why']:
            L.append(f"      answered: {r['why']}")
    if any(not r['why'] for r in got['rows']):
        L.append('Go through each once more, by the picture and by his words: a moment you missed (a new entry in "fun"), or one line why nothing belongs there (a tense or honest part, a scene funny by itself): polish.json "quiet": '
                 f'[{{"line": "L45", "why": "..."}}] (or "at": "3:20"). Never something weak only to fill it. Then: python run.py polish {name} --check')
    return L


# ---------------------------------------------------------------- the count

def counted(pdir, plan, timeline, built=True):
    """One video's numbers."""
    items = [x for x in funjokes.settle(pdir, plan.get('fun') or [], 0)[0] if isinstance(x, dict)]
    n = {k: sum(x.get('kind') == k for x in items) for k in COUNTED}
    n['other'] = len(items) - sum(n.values())
    both = [x for x in plan.get('fun') or [] if isinstance(x, dict) and _origins(x) == set(FROM)]
    chosen = {str(x.get('id')): x.get('from') for x in items}
    total = float(timeline['duration'])
    spans = covered(timeline) if built else planned(pdir, plan, timeline)
    return {**n, 'all': len(items), 'min': total / 60, 'quiet': max((b - a for a, b in gaps(spans, total)), default=0.0), 'picture': sum(x.get('from') == 'picture' for x in items),
            'words': sum(x.get('from') == 'words' for x in items), 'both': len(both), 'won': sum(chosen.get(str(x.get('id'))) == 'picture' for x in both)}


def count_told(pdir, plan, timeline):
    me = counted(pdir, plan, timeline, built=False)
    before = [(v['name'], counted(v['pdir'], v['plan'], v['timeline'])) for v in earlier(pdir)]
    head = ['min', 'all', 'a min', *COUNTED, 'other', 'longest quiet', 'picture/words']

    def row(name, c):
        said = f"{c['picture']}/{c['words']}" if c['picture'] or c['words'] else '-'
        return [name, f"{c['min']:.1f}", str(c['all']), f"{c['all'] / max(0.1, c['min']):.1f}", *(str(c[k]) for k in (*COUNTED, 'other')), f"{c['quiet']:.0f} s", said]
    table = [['', *head], row(Path(pdir).name, me), *(row(n, c) for n, c in before)]
    if len(before) > 2:
        mid = {k: statistics.median(c[k] for _, c in before) for k in ('min', 'all', *COUNTED, 'other', 'quiet')}
        table.append(['the middle of the earlier ones', f"{mid['min']:.1f}", f"{mid['all']:g}", f"{statistics.median(c['all'] / max(0.1, c['min']) for _, c in before):.1f}", *(f'{mid[k]:g}' for k in (*COUNTED, 'other')), f"{mid['quiet']:.0f} s", ''])
    wide = [max(len(r[k]) for r in table) for k in range(len(table[0]))]
    L = ['HOW MUCH FUN, beside his earlier videos (a count, never a number to reach):'] + ['  ' + '  '.join(x.ljust(w) if k == 0 else x.rjust(w) for k, (x, w) in enumerate(zip(r, wide))) for r in table]
    seen = finds(pdir, timeline)
    if seen is not None or me['picture']:
        L.append((f"from the picture: {me['picture']}, from his words: {me['words']}" if me['picture'] or me['words'] else 'no entry says "from" yet') + f" (the look at the pictures found {len(seen or [])})" + (f"; both had an idea for {me['both']} places, the picture's won {me['won']}" if me['both'] else ''))
    elif on(pdir):
        L.append(f'nobody looked for the fun in the picture yet: python run.py fun {Path(pdir).name} --look')
    return L


def command(a):
    """`run.py fun <project> --look | --quiet | --count`"""
    pdir, say = project_dir(a.project or die('which video? python run.py fun <project> --look')), lambda s: print(s, flush=True)
    if a.look:
        look(pdir, a.again, say)
        return
    plan, timeline = load_json(pdir / 'polish.json') or die(f'no polish.json yet: python run.py polish {pdir.name}'), load_json(pdir / 'timeline.json') or die(f'no edit yet: python run.py cut {pdir.name}')
    say('\n'.join((quiet_told if a.quiet else count_told)(pdir, plan, timeline)))
